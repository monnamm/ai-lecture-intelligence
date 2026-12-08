
import argparse
import json
import os
import time

from pathlib import Path
from dotenv import load_dotenv
from google import genai

from lecture_topic_grouper import (
    build_concept_index,
    validate_topic_grouping,
    reconstruct_topic_sections,
    discover_lecture_topics,
)

from evaluation.evaluate_topic_grouping import (
    evaluate_grouping,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
)


def run_evaluation(dataset_path):
    """
    Evaluate AI topic discovery on any compatible
    academic benchmark.
    """

    data = json.loads(
        dataset_path.read_text(encoding="utf-8")
    )

    dataset_name = data["dataset_name"]
    subject = data["subject"]

    # Keep reference answers separate from AI input.
    reference_response = {
        "sections": data["reference_sections"]
    }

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
            "Benchmark contains no concepts."
        )

    if len(concept_index) != data["total_concepts"]:
        raise ValueError(
            "Benchmark concept count mismatch."
        )

    reference_validation = validate_topic_grouping(
        reference_response,
        concept_index,
    )

    if not reference_validation["valid"]:
        raise ValueError(
            "Invalid reference grouping: "
            + "; ".join(
                reference_validation["errors"]
            )
        )

    reference = reconstruct_topic_sections(
        reference_response,
        concept_index,
    )

    reference["grouping_method"] = (
        "benchmark_reference"
    )

    # Load existing Gemini configuration.

    load_dotenv(BACKEND_DIR / ".env")

    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL")

    if not api_key or not model:
        raise RuntimeError(
            "Missing Gemini configuration."
        )

    client = genai.Client(
        api_key=api_key
    )

    print("CROSS-SUBJECT TOPIC GROUPING")
    print("=" * 60)

    print(f"Dataset: {dataset_name}")
    print(f"Subject: {subject}")
    print(f"Model: {model}")
    print(f"Concepts: {len(concept_index)}")
    print(
        f"Reference sections: "
        f"{reference['section_count']}"
    )

    # Execute live AI topic discovery.

    start_time = time.perf_counter()

    prediction = discover_lecture_topics(
        organised_summary=ai_input,
        client=client,
        model=model,
    )

    elapsed_time = (
        time.perf_counter() - start_time
    )

    # Verify original concept preservation.

    reconstructed_ids = []

    for section in prediction["sections"]:
        for concept in section["concepts"]:
            concept_id = concept["concept_id"]

            reconstructed_ids.append(concept_id)

            assert concept == concept_index[concept_id], (
                f"Modified concept: {concept_id}"
            )

    assert len(reconstructed_ids) == len(
        concept_index
    )

    assert len(set(reconstructed_ids)) == len(
        reconstructed_ids
    )

    assert set(reconstructed_ids) == set(
        concept_index
    )

    # Compare against reference grouping.

    metrics = evaluate_grouping(
        reference,
        prediction,
    )

    print("\nREFERENCE SECTIONS")
    print("=" * 60)

    for section in reference["sections"]:
        print(f"\n{section['title']}")

        for concept in section["concepts"]:
            print(
                f"  {concept['concept_id']} | "
                f"{concept['concept']}"
            )

    print("\nAI-GENERATED SECTIONS")
    print("=" * 60)

    for section in prediction["sections"]:
        print(f"\n{section['title']}")

        for concept in section["concepts"]:
            print(
                f"  {concept['concept_id']} | "
                f"{concept['concept']}"
            )

    print("\nSTRUCTURAL INTEGRITY")
    print("=" * 60)

    print("Concept retention: 100.00%")
    print("Missing concepts: 0")
    print("Duplicate concepts: 0")
    print("Modified concept records: 0")

    print("\nPAIRWISE EVALUATION")
    print("=" * 60)

    print(
        "Total concept pairs:",
        metrics["total_pairs"],
    )

    print(
        "True positives:",
        metrics["true_positive"],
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
        "True negatives:",
        metrics["true_negative"],
    )

    print("\nAGREEMENT METRICS")
    print("-" * 60)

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
        "\nIdentical partition:",
        metrics["identical_partition"],
    )

    print(
        f"Processing time: "
        f"{elapsed_time:.2f} seconds"
    )

    report = {
        "dataset_name": dataset_name,
        "dataset_type": data.get(
            "dataset_type", "unknown"
        ),
        "subject": subject,
        "model": model,
        "concept_retention_percent": 100.0,
        "missing_concepts": 0,
        "duplicate_concepts": 0,
        "modified_concept_records": 0,
        "processing_time_seconds": round(
            elapsed_time, 2
        ),
        "metrics": metrics,
        "reference": reference,
        "prediction": prediction,
    }

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    output_path = (
        OUTPUT_DIR
        / f"{dataset_name}_results.json"
    )

    output_path.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\nSaved to:")
    print(output_path)

    print(
        "\nCross-subject evaluation completed."
    )


def main():
    parser = argparse.ArgumentParser(
        description=(
            "Evaluate AI topic grouping "
            "across academic subjects."
        )
    )

    parser.add_argument(
        "--dataset",
        required=True,
        type=Path,
        help="Path to a benchmark JSON file.",
    )

    args = parser.parse_args()

    run_evaluation(
        args.dataset.resolve()
    )


if __name__ == "__main__":
    main()
