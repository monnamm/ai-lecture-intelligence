
import hashlib
import json

from collections import defaultdict
from pathlib import Path
from statistics import mean, pstdev

from lecture_topic_grouper_experimental import (
    SUPPORTED_CONFIGURATIONS,
    build_experimental_grouping_prompt,
)

from evaluation.test_experimental_topic_grouping import (
    prepare_dataset,
)

from evaluation.test_topic_grouping_reproducibility import (
    verify_concept_integrity,
)

from evaluation.evaluate_topic_grouping import (
    evaluate_grouping,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

MANIFEST_PATH = (
    BACKEND_DIR
    / "evaluation"
    / "robustness_datasets"
    / "chronology"
    / "manifest.json"
)

RESULTS_ROOT = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "prompt_comparison"
)

OUTPUT_PATH = (
    RESULTS_ROOT
    / "consolidated_prompt_comparison.json"
)

SUBJECTS = (
    "Machine Learning",
    "Operating Systems",
    "Psychology",
)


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


def collect_experiments(expected_datasets):

    successful = defaultdict(list)
    failed = defaultdict(list)

    for path in sorted(
        RESULTS_ROOT.glob("*/session_summary.json")
    ):

        summary = load_json(path)

        dataset_name = summary["dataset_name"]

        if dataset_name not in expected_datasets:
            continue

        results = summary["results"]

        assert len(results) == (
            summary["attempted_experiments"]
        )

        assert sum(
            result["status"] == "success"
            for result in results
        ) == summary["successful_experiments"]

        assert sum(
            result["status"] == "failed"
            for result in results
        ) == summary["failed_experiments"]

        for result in results:

            configuration = result["configuration"]

            assert configuration in (
                SUPPORTED_CONFIGURATIONS
            )

            assert result["dataset_name"] == dataset_name

            assert result["model"] == summary["model"]

            result_path = (
                path.parent
                / f"{configuration}.json"
            )

            assert load_json(result_path) == result

            key = (
                dataset_name,
                configuration,
            )

            record = {
                "session_id": summary["session_id"],
                "result_path": str(
                    result_path.relative_to(BACKEND_DIR)
                ),
                "result": result,
            }

            if result["status"] == "success":

                successful[key].append(record)

            elif result["status"] == "failed":

                failed[key].append(record)

            else:

                raise ValueError(
                    "Unexpected experiment status."
                )

    return successful, failed


def validate_experiment(record, dataset):

    result = record["result"]

    configuration = result["configuration"]

    prompt = build_experimental_grouping_prompt(
        dataset["concept_index"],
        configuration,
    )

    expected_hash = hashlib.sha256(
        prompt.encode("utf-8")
    ).hexdigest()

    assert result["prompt_sha256"] == expected_hash

    assert result["prompt_characters"] == len(prompt)

    assert result["reference"] == dataset["reference"]

    assert result["subject"] == dataset["subject"]

    integrity = verify_concept_integrity(
        result["prediction"],
        dataset["concept_index"],
    )

    assert integrity["valid"]

    assert integrity == result["integrity"]

    recalculated_metrics = evaluate_grouping(
        dataset["reference"],
        result["prediction"],
    )

    assert recalculated_metrics == result["metrics"]

    assert recalculated_metrics["pairwise_f1"] is not None

    return True


def aggregate_metrics(records):

    results = [
        record["result"]
        for record in records
    ]

    scores = [
        result["metrics"]["pairwise_f1"]
        for result in results
    ]

    tp = sum(
        result["metrics"]["true_positive"]
        for result in results
    )

    fp = sum(
        result["metrics"]["false_positive"]
        for result in results
    )

    fn = sum(
        result["metrics"]["false_negative"]
        for result in results
    )

    tn = sum(
        result["metrics"]["true_negative"]
        for result in results
    )

    total_pairs = tp + fp + fn + tn

    exact_matches = sum(
        result["metrics"]["identical_partition"]
        for result in results
    )

    return {
        "experiments": len(results),

        "concept_instances": sum(
            result["metrics"]["total_concepts"]
            for result in results
        ),

        "total_pairs": total_pairs,

        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "true_negative": tn,

        "mean_f1": mean(scores),
        "minimum_f1": min(scores),
        "maximum_f1": max(scores),

        "f1_standard_deviation": pstdev(scores),

        "micro_precision": (
            tp / (tp + fp)
            if tp + fp else None
        ),

        "micro_recall": (
            tp / (tp + fn)
            if tp + fn else None
        ),

        "micro_f1": (
            2 * tp / (2 * tp + fp + fn)
            if 2 * tp + fp + fn else None
        ),

        "pooled_rand_index": (
            (tp + tn) / total_pairs
            if total_pairs else None
        ),

        "exact_partition_matches": exact_matches,

        "exact_partition_rate": (
            exact_matches / len(results)
        ),

        "mean_concept_retention": mean(
            result["integrity"]["concept_retention"]
            for result in results
        ),

        "mean_latency_seconds": mean(
            result["processing_time_seconds"]
            for result in results
        ),

        "mean_prompt_characters": mean(
            result["prompt_characters"]
            for result in results
        ),
    }


def print_metrics(metrics):

    print("Experiments:", metrics["experiments"])

    for key in (
        "mean_f1",
        "minimum_f1",
        "maximum_f1",
        "f1_standard_deviation",
        "micro_precision",
        "micro_recall",
        "micro_f1",
        "pooled_rand_index",
        "exact_partition_rate",
        "mean_concept_retention",
    ):

        value = metrics[key]

        formatted = (
            f"{value:.2%}"
            if value is not None
            else "Undefined"
        )

        print(f"{key}: {formatted}")

    print(
        "Exact partitions:",
        metrics["exact_partition_matches"],
        "/",
        metrics["experiments"],
    )

    print(
        "False positives:",
        metrics["false_positive"],
    )

    print(
        "False negatives:",
        metrics["false_negative"],
    )

    print(
        "Mean latency:",
        f"{metrics['mean_latency_seconds']:.3f}",
        "seconds",
    )

    print(
        "Mean prompt characters:",
        f"{metrics['mean_prompt_characters']:.1f}",
    )


def main():

    manifest = load_json(MANIFEST_PATH)

    expected_datasets = {
        item["dataset_name"]: item
        for item in manifest["datasets"]
    }

    expected_keys = {
        (dataset_name, configuration)

        for dataset_name in expected_datasets

        for configuration in SUPPORTED_CONFIGURATIONS
    }

    successful, failed = collect_experiments(
        expected_datasets
    )

    missing_keys = (
        expected_keys - set(successful)
    )

    if missing_keys:

        raise ValueError(
            f"Missing successful experiments: {missing_keys}"
        )

    assert set(successful) == expected_keys

    validated = []
    recovered_experiments = []

    print("CONSOLIDATED PROMPT COMPARISON")
    print("=" * 60)

    for dataset_name, item in expected_datasets.items():

        dataset = prepare_dataset(
            BACKEND_DIR / item["variant_path"]
        )

        print(
            f"\n{item['subject']} | Seed {item['seed']}"
        )

        print("-" * 60)

        for configuration in SUPPORTED_CONFIGURATIONS:

            key = (
                dataset_name,
                configuration,
            )

            candidates = successful[key]

            if len(candidates) != 1:

                raise ValueError(
                    "Multiple successful experiments "
                    f"for {key}. Explicit selection required."
                )

            record = candidates[0]

            validate_experiment(
                record,
                dataset,
            )

            result = record["result"]

            for failed_record in failed.get(key, []):

                failed_result = failed_record["result"]

                assert failed_result["model"] == result["model"]

                assert failed_result["prompt_sha256"] == (
                    result["prompt_sha256"]
                )

            if failed.get(key):

                recovered_experiments.append({
                    "dataset_name": dataset_name,
                    "configuration": configuration,
                    "successful_session": record["session_id"],
                    "failed_sessions": [
                        entry["session_id"]
                        for entry in failed[key]
                    ],
                })

            validated.append(record)

            print(
                f"[PASS] {configuration} | "
                f"F1: {result['metrics']['pairwise_f1']:.2%} | "
                f"Exact: {result['metrics']['identical_partition']}"
            )

    models = {
        record["result"]["model"]
        for record in validated
    }

    assert len(models) == 1

    assert len(validated) == len(expected_keys)

    configuration_reports = {}

    print("\nAGGREGATE CONFIGURATION RESULTS")
    print("=" * 60)

    for configuration in SUPPORTED_CONFIGURATIONS:

        selected = [
            record
            for record in validated
            if record["result"]["configuration"]
            == configuration
        ]

        metrics = aggregate_metrics(selected)

        assert metrics["total_pairs"] == (
            manifest["total_preserved_pair_relationships"]
        )

        assert metrics["concept_instances"] == (
            manifest["total_concept_instances"]
        )

        configuration_failures = sum(
            len(records)
            for key, records in failed.items()
            if key[1] == configuration
        )

        attempts = (
            len(selected) + configuration_failures
        )

        subject_reports = {}

        print(f"\n{configuration.upper()}")
        print("-" * 60)

        print_metrics(metrics)

        print("\nPER-SUBJECT MEAN F1")

        for subject in SUBJECTS:

            subject_records = [
                record
                for record in selected
                if record["result"]["subject"] == subject
            ]

            subject_metrics = aggregate_metrics(
                subject_records
            )

            subject_reports[subject] = subject_metrics

            print(
                f"{subject}: "
                f"{subject_metrics['mean_f1']:.2%}"
            )

        configuration_reports[configuration] = {
            "metrics": metrics,
            "subjects": subject_reports,
            "logical_attempts": attempts,
            "failed_attempts": configuration_failures,
            "operational_success_rate": (
                len(selected) / attempts
            ),
        }

    baseline_f1 = configuration_reports[
        "v1_baseline"
    ]["metrics"]["mean_f1"]

    print("\nIMPROVEMENT OVER BASELINE")
    print("=" * 60)

    for configuration, report in (
        configuration_reports.items()
    ):

        improvement = (
            report["metrics"]["mean_f1"]
            - baseline_f1
        ) * 100

        report["mean_f1_improvement_pp"] = improvement

        print(
            f"{configuration}: "
            f"{improvement:+.2f} percentage points"
        )

    ranking = sorted(
        SUPPORTED_CONFIGURATIONS,
        key=lambda configuration: (
            -configuration_reports[
                configuration
            ]["metrics"]["mean_f1"]
        ),
    )

    print("\nDESCRIPTIVE CONFIGURATION RANKING")
    print("=" * 60)

    for position, configuration in enumerate(
        ranking,
        start=1,
    ):

        print(
            f"{position}. {configuration} | "
            f"{configuration_reports[configuration]['metrics']['mean_f1']:.2%}"
        )

    failure_records = [
        record
        for records in failed.values()
        for record in records
    ]

    total_failures = len(failure_records)

    total_attempts = (
        len(validated) + total_failures
    )

    report = {
        "experiment_type": "chronology_prompt_comparison",

        "model": next(iter(models)),

        "dataset_count": len(expected_datasets),

        "configuration_count": len(
            SUPPORTED_CONFIGURATIONS
        ),

        "planned_experiments": len(expected_keys),

        "successful_experiments": len(validated),

        "logical_attempts": total_attempts,

        "failed_attempts": total_failures,

        "operational_success_rate": (
            len(validated) / total_attempts
        ),

        "recovered_experiments": recovered_experiments,

        "concept_instances": sum(
            record["result"]["metrics"]["total_concepts"]
            for record in validated
        ),

        "evaluated_pairs": sum(
            record["result"]["metrics"]["total_pairs"]
            for record in validated
        ),

        "configurations": configuration_reports,

        "descriptive_ranking": ranking,

        "production_configuration_selected": False,

        "successful_records": validated,

        "failed_records": failure_records,

        "limitations": [
            "Synthetic benchmarks contain 28 distinct concepts.",
            "Chronology variants reuse the same academic concepts.",
            "Reference groupings are authored benchmarks.",
            "Alternative academically valid groupings may be penalised.",
            "One successful result per configuration and variant.",
            "Prompt design was informed by benchmark failures.",
            "Independent held-out evaluation remains necessary.",
            "Logical attempts do not count internal API retries.",
        ],
    }

    save_json(
        OUTPUT_PATH,
        report,
    )

    print("\nFINAL EXPERIMENT VALIDATION")
    print("=" * 60)

    print("Datasets:", report["dataset_count"])

    print(
        "Successful experiments:",
        report["successful_experiments"],
    )

    print(
        "Logical attempts:",
        report["logical_attempts"],
    )

    print(
        "Historical failures:",
        report["failed_attempts"],
    )

    print(
        "Recovered experiments:",
        len(recovered_experiments),
    )

    print(
        "Operational success rate:",
        f"{report['operational_success_rate']:.2%}",
    )

    print(
        "Concept instances:",
        report["concept_instances"],
    )

    print(
        "Evaluated pairs:",
        report["evaluated_pairs"],
    )

    print("Concept retention: 100%")
    print("Missing concepts: 0")
    print("Duplicate concepts: 0")
    print("Modified records: 0")

    print("\nReport saved to:")
    print(OUTPUT_PATH)

    print("\nAPI requests: 0")

    print(
        "\nAll experimental results "
        "validated and aggregated."
    )


if __name__ == "__main__":
    main()
