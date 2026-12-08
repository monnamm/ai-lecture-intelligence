
import argparse
import hashlib
import json
import os
import time

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from dotenv import load_dotenv
from google import genai

from lecture_topic_grouper import (
    build_concept_index,
    validate_topic_grouping,
    reconstruct_topic_sections,
)

from lecture_topic_grouper_experimental import (
    SUPPORTED_CONFIGURATIONS,
    build_experimental_grouping_prompt,
    discover_experimental_topics,
)

from evaluation.evaluate_topic_grouping import (
    evaluate_grouping,
)

from evaluation.test_topic_grouping_reproducibility import (
    verify_concept_integrity,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "prompt_comparison"
)

CLASSIFICATION_KEYS = (
    "explained_concepts",
    "mentioned_concepts",
    "uncertain_concepts",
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


def prepare_dataset(dataset_path):

    dataset = load_json(dataset_path)

    ai_input = {
        "chunk_count": dataset.get("chunk_count"),
    }

    for key in CLASSIFICATION_KEYS:

        ai_input[key] = dataset.get(key, [])

    concept_index = build_concept_index(
        ai_input
    )

    if not concept_index:

        raise ValueError(
            "Dataset contains no concepts."
        )

    if len(concept_index) != dataset["total_concepts"]:

        raise ValueError(
            "Dataset concept count mismatch."
        )

    reference_response = {
        "sections": dataset["reference_sections"]
    }

    validation = validate_topic_grouping(
        reference_response,
        concept_index,
    )

    if not validation["valid"]:

        raise ValueError(
            "Invalid reference grouping: "
            + "; ".join(validation["errors"])
        )

    reference = reconstruct_topic_sections(
        reference_response,
        concept_index,
    )

    reference["grouping_method"] = (
        "benchmark_reference"
    )

    return {
        "dataset_name": dataset["dataset_name"],
        "dataset_type": dataset["dataset_type"],
        "subject": dataset["subject"],
        "ai_input": ai_input,
        "concept_index": concept_index,
        "reference": reference,
    }


def run_experiment(
    dataset,
    configuration,
    client,
    model,
):

    prompt = build_experimental_grouping_prompt(
        dataset["concept_index"],
        configuration,
    )

    prompt_hash = hashlib.sha256(
        prompt.encode("utf-8")
    ).hexdigest()

    result = {
        "dataset_name": dataset["dataset_name"],
        "dataset_type": dataset["dataset_type"],
        "subject": dataset["subject"],
        "configuration": configuration,
        "model": model,
        "prompt_characters": len(prompt),
        "prompt_sha256": prompt_hash,
        "started_at": datetime.now(
            timezone.utc
        ).isoformat(),
        "status": "failed",
    }

    start_time = time.perf_counter()

    stage = "topic_discovery"

    try:

        prediction = discover_experimental_topics(
            organised_summary=dataset["ai_input"],
            client=client,
            model=model,
            configuration=configuration,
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

        result["reference"] = dataset["reference"]

        result["status"] = "success"

    except Exception as error:

        result["failure_stage"] = stage

        result["error_type"] = type(error).__name__

    result["processing_time_seconds"] = round(
        time.perf_counter() - start_time,
        3,
    )

    return result


def print_result(result):

    print("\nEXPERIMENT RESULT")
    print("-" * 60)

    print(
        "Configuration:",
        result["configuration"],
    )

    print("Status:", result["status"])

    if result["status"] != "success":

        print(
            "Failure stage:",
            result.get("failure_stage"),
        )

        print(
            "Error type:",
            result.get("error_type"),
        )

        return

    metrics = result["metrics"]

    integrity = result["integrity"]

    print("\nAI-GENERATED SECTIONS")

    for section in result["prediction"]["sections"]:

        print(f"\n{section['title']}")

        for concept in section["concepts"]:

            print(
                f"  {concept['concept_id']} | "
                f"{concept['concept']}"
            )

    print("\nAGREEMENT METRICS")

    for metric in (
        "pairwise_precision",
        "pairwise_recall",
        "pairwise_f1",
        "rand_index",
    ):

        value = metrics[metric]

        formatted = (
            f"{value:.2%}"
            if value is not None
            else "Undefined"
        )

        print(f"{metric}: {formatted}")

    print(
        "Identical partition:",
        metrics["identical_partition"],
    )

    print(
        "Concept retention:",
        f"{integrity['concept_retention']:.2%}",
    )

    print(
        "Duplicate concepts:",
        integrity["duplicate_concepts"],
    )

    print(
        "Modified records:",
        integrity["modified_concept_records"],
    )

    print(
        "Processing time:",
        result["processing_time_seconds"],
        "seconds",
    )


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--dataset",
        required=True,
        type=Path,
    )

    parser.add_argument(
        "--configuration",
        choices=(
            "all",
            *SUPPORTED_CONFIGURATIONS,
        ),
        default="all",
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

    if args.delay < 0:

        parser.error(
            "--delay cannot be negative."
        )

    dataset = prepare_dataset(
        args.dataset
    )

    configurations = (
        SUPPORTED_CONFIGURATIONS
        if args.configuration == "all"
        else (args.configuration,)
    )

    print("EXPERIMENTAL TOPIC GROUPING")
    print("=" * 60)

    print("Dataset:", dataset["dataset_name"])
    print("Subject:", dataset["subject"])
    print("Concepts:", len(dataset["concept_index"]))

    print(
        "Configurations:",
        len(configurations),
    )

    if args.dry_run:

        print("\nDRY RUN")
        print("-" * 60)

        for configuration in configurations:

            prompt = build_experimental_grouping_prompt(
                dataset["concept_index"],
                configuration,
            )

            print(
                f"[PASS] {configuration} | "
                f"{len(prompt)} characters"
            )

        print(
            "\nPlanned experiments:",
            len(configurations),
        )

        print("Actual API requests: 0")
        print("Output files created: 0")

        return

    load_dotenv(BACKEND_DIR / ".env")

    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL")

    if not api_key or not model:

        raise RuntimeError(
            "GEMINI_API_KEY and GEMINI_MODEL "
            "must be configured."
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
        OUTPUT_DIR
        / session_id
    )

    results = []

    print("Model:", model)
    print("Session:", session_id)

    for position, configuration in enumerate(
        configurations
    ):

        print("\n" + "=" * 60)

        result = run_experiment(
            dataset=dataset,
            configuration=configuration,
            client=client,
            model=model,
        )

        results.append(result)

        result_path = (
            session_dir
            / f"{configuration}.json"
        )

        save_json(
            result_path,
            result,
        )

        print_result(result)

        print("\nSaved:", result_path)

        if position < len(configurations) - 1:

            time.sleep(args.delay)

    successful = [
        result
        for result in results
        if result["status"] == "success"
    ]

    summary = {
        "session_id": session_id,
        "dataset_name": dataset["dataset_name"],
        "model": model,
        "attempted_experiments": len(results),
        "successful_experiments": len(successful),
        "failed_experiments": (
            len(results) - len(successful)
        ),
        "results": results,
    }

    summary_path = (
        session_dir
        / "session_summary.json"
    )

    save_json(
        summary_path,
        summary,
    )

    print("\nCONFIGURATION COMPARISON")
    print("=" * 60)

    for result in results:

        configuration = result["configuration"]

        if result["status"] == "success":

            f1 = result["metrics"]["pairwise_f1"]

            formatted = (
                f"{f1:.2%}"
                if f1 is not None
                else "Undefined"
            )

            print(
                f"{configuration}: "
                f"F1 = {formatted}"
            )

        else:

            print(f"{configuration}: FAILED")

    print("\nSuccessful:", len(successful))

    print(
        "Failed:",
        len(results) - len(successful),
    )

    print("\nSession summary:")
    print(summary_path)

    if len(successful) != len(results):

        raise SystemExit(1)

    print("\nExperimental comparison completed.")


if __name__ == "__main__":
    main()
