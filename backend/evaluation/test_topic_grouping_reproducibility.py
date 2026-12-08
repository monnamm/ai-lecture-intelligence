
import argparse
import json
import os
import time

from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, pstdev
from uuid import uuid4

from dotenv import load_dotenv
from google import genai

from lecture_topic_grouper import (
    build_concept_index,
    reconstruct_topic_sections,
    discover_lecture_topics,
)

from evaluation.evaluate_topic_grouping import (
    evaluate_grouping,
    build_membership_map,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

REAL_LECTURE_DIR = (
    BACKEND_DIR / "data" / "real_lectures"
)

OUTPUT_DIR = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "reproducibility"
)

DATASETS = {
    "automata": {
        "subject": "Automata Theory",
        "dataset_type": "real_lecture",
        "input_path": (
            REAL_LECTURE_DIR
            / "structured_summary_30min_v2.json"
        ),
        "reference_path": (
            REAL_LECTURE_DIR
            / "topic_grouped_summary_30min_v2.json"
        ),
    },
    "ml": {
        "subject": "Machine Learning",
        "dataset_type": "synthetic",
        "input_path": (
            BACKEND_DIR
            / "evaluation"
            / "ml_topic_grouping_eval.json"
        ),
    },
    "os": {
        "subject": "Operating Systems",
        "dataset_type": "synthetic_interleaved",
        "input_path": (
            BACKEND_DIR
            / "evaluation"
            / "os_topic_grouping_eval.json"
        ),
    },
    "psychology": {
        "subject": "Psychology",
        "dataset_type": "synthetic_irregular_interleaved",
        "input_path": (
            BACKEND_DIR
            / "evaluation"
            / "psychology_topic_grouping_eval.json"
        ),
    },
}


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def save_json(path, data):
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = path.with_suffix(".tmp")

    temporary_path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    temporary_path.replace(path)


def prepare_dataset(dataset_key):
    config = DATASETS[dataset_key]

    data = load_json(
        config["input_path"]
    )

    # Explicitly exclude reference answers
    # from the AI input.

    ai_input = {
        "chunk_count": data.get("chunk_count"),
        "explained_concepts": data.get(
            "explained_concepts", []
        ),
        "mentioned_concepts": data.get(
            "mentioned_concepts", []
        ),
        "uncertain_concepts": data.get(
            "uncertain_concepts", []
        ),
    }

    concept_index = build_concept_index(
        ai_input
    )

    if not concept_index:
        raise ValueError(
            "Dataset contains no concepts."
        )

    if len(concept_index) != data["total_concepts"]:
        raise ValueError(
            "Dataset concept count mismatch."
        )

    if "reference_path" in config:
        reference = load_json(
            config["reference_path"]
        )

        reference_type = "keyword_based_baseline"

    else:
        reference_response = {
            "sections": data["reference_sections"]
        }

        reference = reconstruct_topic_sections(
            reference_response,
            concept_index,
        )

        reference["grouping_method"] = (
            "benchmark_reference"
        )

        reference_type = (
            "authored_synthetic_reference"
        )

    reference_membership = build_membership_map(
        reference
    )

    expected_keys = {
        (
            concept["concept"],
            concept["timestamp"],
        )
        for concept in concept_index.values()
    }

    if len(expected_keys) != len(concept_index):
        raise ValueError(
            "Duplicate concept identity in input."
        )

    if set(reference_membership) != expected_keys:
        raise ValueError(
            "Reference and input concepts differ."
        )

    return {
        "dataset_key": dataset_key,
        "subject": config["subject"],
        "dataset_type": config["dataset_type"],
        "reference_type": reference_type,
        "ai_input": ai_input,
        "concept_index": concept_index,
        "reference": reference,
    }


def verify_concept_integrity(
    prediction,
    concept_index,
):
    observed_ids = []
    modified_records = 0

    for section in prediction["sections"]:
        for concept in section["concepts"]:
            concept_id = concept["concept_id"]

            observed_ids.append(concept_id)

            if concept != concept_index.get(
                concept_id
            ):
                modified_records += 1

    expected_ids = set(concept_index)
    observed_set = set(observed_ids)

    missing_ids = sorted(
        expected_ids - observed_set
    )

    unknown_ids = sorted(
        observed_set - expected_ids
    )

    duplicate_count = (
        len(observed_ids) - len(observed_set)
    )

    retained_count = len(
        expected_ids & observed_set
    )

    retention = (
        retained_count / len(expected_ids)
    )

    valid = (
        not missing_ids
        and not unknown_ids
        and duplicate_count == 0
        and modified_records == 0
    )

    return {
        "valid": valid,
        "concept_retention": retention,
        "missing_ids": missing_ids,
        "unknown_ids": unknown_ids,
        "duplicate_concepts": duplicate_count,
        "modified_concept_records": modified_records,
    }


def run_single_experiment(
    dataset,
    client,
    model,
    run_number,
):
    start_time = time.perf_counter()

    result = {
        "run_number": run_number,
        "dataset_key": dataset["dataset_key"],
        "subject": dataset["subject"],
        "model": model,
        "started_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "status": "failed",
    }

    stage = "topic_discovery"

    try:
        prediction = discover_lecture_topics(
            organised_summary=dataset["ai_input"],
            client=client,
            model=model,
        )

        result["prediction"] = prediction

        stage = "integrity_validation"

        integrity = verify_concept_integrity(
            prediction,
            dataset["concept_index"],
        )

        result["integrity"] = integrity

        if not integrity["valid"]:
            raise ValueError(
                "Concept integrity validation failed."
            )

        stage = "reference_evaluation"

        metrics = evaluate_grouping(
            dataset["reference"],
            prediction,
        )

        result["metrics"] = metrics
        result["status"] = "success"

    except Exception as error:
        result["failure_stage"] = stage
        result["error_type"] = type(error).__name__

        # Avoid storing potentially sensitive
        # exception messages in evaluation files.

    result["processing_time_seconds"] = round(
        time.perf_counter() - start_time,
        3,
    )

    return result


def calculate_statistics(runs):
    successful = [
        run for run in runs
        if run["status"] == "success"
    ]

    failed = [
        run for run in runs
        if run["status"] == "failed"
    ]

    f1_values = [
        run["metrics"]["pairwise_f1"]
        for run in successful
        if run["metrics"]["pairwise_f1"]
        is not None
    ]

    exact_matches = sum(
        run["metrics"]["identical_partition"]
        for run in successful
    )

    latency_values = [
        run["processing_time_seconds"]
        for run in successful
    ]

    # Compare every successful prediction
    # against every other successful prediction.

    agreement_scores = []

    for i in range(len(successful)):
        for j in range(i + 1, len(successful)):
            comparison = evaluate_grouping(
                successful[i]["prediction"],
                successful[j]["prediction"],
            )

            agreement_scores.append(
                comparison["rand_index"]
            )

    return {
        "attempted_runs": len(runs),
        "successful_runs": len(successful),
        "failed_runs": len(failed),
        "run_failure_rate": (
            len(failed) / len(runs)
            if runs else None
        ),
        "mean_f1": (
            mean(f1_values)
            if f1_values else None
        ),
        "min_f1": (
            min(f1_values)
            if f1_values else None
        ),
        "max_f1": (
            max(f1_values)
            if f1_values else None
        ),
        "f1_standard_deviation": (
            pstdev(f1_values)
            if len(f1_values) >= 2 else None
        ),
        "exact_partition_matches": exact_matches,
        "exact_partition_rate_successful": (
            exact_matches / len(successful)
            if successful else None
        ),
        "exact_partition_rate_all_attempts": (
            exact_matches / len(runs)
            if runs else None
        ),
        "mean_successful_latency_seconds": (
            round(mean(latency_values), 3)
            if latency_values else None
        ),
        "mean_concept_retention": (
            mean(
                run["integrity"]["concept_retention"]
                for run in successful
            )
            if successful else None
        ),
        "inter_run_comparisons": len(
            agreement_scores
        ),
        "mean_inter_run_rand_index": (
            mean(agreement_scores)
            if agreement_scores else None
        ),
    }


def format_value(key, value):
    if value is None:
        return "Undefined"

    percentage_keys = {
        "run_failure_rate",
        "mean_f1",
        "min_f1",
        "max_f1",
        "f1_standard_deviation",
        "exact_partition_rate_successful",
        "exact_partition_rate_all_attempts",
        "mean_concept_retention",
        "mean_inter_run_rand_index",
    }

    if key in percentage_keys:
        return f"{value:.2%}"

    return str(value)


def evaluate_dataset(
    dataset,
    client,
    model,
    number_of_runs,
    session_dir,
    delay,
):
    dataset_key = dataset["dataset_key"]

    dataset_dir = (
        session_dir / dataset_key
    )

    print("\n" + "=" * 60)
    print(dataset["subject"].upper())
    print("=" * 60)

    print(
        "Concepts:",
        len(dataset["concept_index"]),
    )

    print("Requested runs:", number_of_runs)

    runs = []

    for run_number in range(
        1,
        number_of_runs + 1,
    ):
        print(
            f"\nRun {run_number}/{number_of_runs}",
            flush=True,
        )

        result = run_single_experiment(
            dataset=dataset,
            client=client,
            model=model,
            run_number=run_number,
        )

        runs.append(result)

        run_path = (
            dataset_dir
            / f"run_{run_number:03d}.json"
        )

        save_json(run_path, result)

        if result["status"] == "success":
            f1 = result["metrics"]["pairwise_f1"]

            print(
                "F1:",
                format_value("mean_f1", f1),
            )

            print(
                "Exact partition:",
                result["metrics"][
                    "identical_partition"
                ],
            )

        else:
            print(
                "[FAILED]",
                result["failure_stage"],
                result["error_type"],
            )

        print(
            "Processing time:",
            result["processing_time_seconds"],
            "seconds",
        )

        print("Run saved:", run_path.name)

        if run_number < number_of_runs:
            time.sleep(delay)

    statistics = calculate_statistics(runs)

    report = {
        "dataset_key": dataset_key,
        "subject": dataset["subject"],
        "dataset_type": dataset["dataset_type"],
        "reference_type": dataset["reference_type"],
        "model": model,
        "concept_count": len(
            dataset["concept_index"]
        ),
        "statistics": statistics,
        "runs": runs,
    }

    save_json(
        dataset_dir / "summary.json",
        report,
    )

    print("\nDATASET STATISTICS")
    print("-" * 60)

    for key, value in statistics.items():
        print(
            f"{key}: {format_value(key, value)}"
        )

    return report


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Evaluate repeated AI topic discovery."
        )
    )

    parser.add_argument(
        "--dataset",
        choices=[
            "all",
            *DATASETS.keys(),
        ],
        default="all",
    )

    parser.add_argument(
        "--runs",
        type=int,
        default=5,
    )

    parser.add_argument(
        "--delay",
        type=float,
        default=2.0,
    )

    parser.add_argument(
        "--dry-run",
        action="store_true",
    )

    args = parser.parse_args()

    if args.runs < 1:
        parser.error(
            "--runs must be at least 1."
        )

    if args.delay < 0:
        parser.error(
            "--delay cannot be negative."
        )

    selected_keys = (
        list(DATASETS)
        if args.dataset == "all"
        else [args.dataset]
    )

    datasets = [
        prepare_dataset(key)
        for key in selected_keys
    ]

    print("TOPIC GROUPING REPRODUCIBILITY")
    print("=" * 60)

    print("Datasets:", len(datasets))
    print("Runs per dataset:", args.runs)
    print(
        "Planned experiments:",
        len(datasets) * args.runs,
    )

    for dataset in datasets:
        print(
            "[PASS]",
            dataset["subject"],
            "| Concepts:",
            len(dataset["concept_index"]),
        )

    if args.dry_run:
        print(
            "\nDry run completed."
        )

        print("API requests: 0")
        print("Output files created: 0")

        return

    load_dotenv(
        BACKEND_DIR / ".env"
    )

    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL")

    if not api_key or not model:
        raise RuntimeError(
            "Missing Gemini configuration."
        )

    client = genai.Client(
        api_key=api_key
    )

    session_id = (
        datetime.now(timezone.utc).strftime(
            "%Y%m%dT%H%M%SZ"
        )
        + "_"
        + uuid4().hex[:8]
    )

    session_dir = (
        OUTPUT_DIR / session_id
    )

    session_dir.mkdir(
        parents=True,
        exist_ok=False,
    )

    print("Model:", model)
    print("Session:", session_id)

    reports = []

    for dataset in datasets:
        report = evaluate_dataset(
            dataset=dataset,
            client=client,
            model=model,
            number_of_runs=args.runs,
            session_dir=session_dir,
            delay=args.delay,
        )

        reports.append(report)

    all_runs = [
        run
        for report in reports
        for run in report["runs"]
    ]

    total_attempts = len(all_runs)

    total_successful = sum(
        run["status"] == "success"
        for run in all_runs
    )

    total_exact_matches = sum(
        run["metrics"]["identical_partition"]
        for run in all_runs
        if run["status"] == "success"
    )

    session_report = {
        "session_id": session_id,
        "model": model,
        "dataset_count": len(reports),
        "runs_per_dataset": args.runs,
        "total_attempts": total_attempts,
        "successful_runs": total_successful,
        "failed_runs": (
            total_attempts - total_successful
        ),
        "exact_partition_matches": (
            total_exact_matches
        ),
        "overall_exact_partition_rate": (
            total_exact_matches / total_attempts
        ),
        "datasets": reports,
    }

    save_json(
        session_dir / "session_summary.json",
        session_report,
    )

    print("\nSESSION COMPLETE")
    print("=" * 60)

    print("Total attempts:", total_attempts)
    print("Successful runs:", total_successful)

    print(
        "Failed runs:",
        total_attempts - total_successful,
    )

    print(
        "Exact partition matches:",
        total_exact_matches,
    )

    print("\nResults directory:")
    print(session_dir)


if __name__ == "__main__":
    main()
