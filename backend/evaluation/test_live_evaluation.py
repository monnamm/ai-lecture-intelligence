
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from lecture_summariser import summarise_lecture
from evaluation.concept_resolver import resolve_concept
from evaluation.evaluation_report import build_evaluation_report


DATASET_PATH = Path(__file__).parent / "automata_extended_eval.json"

with DATASET_PATH.open("r", encoding="utf-8") as file:
    dataset = json.load(file)


def map_predictions(predicted_concepts):
    mapped = []
    seen_concepts = set()

    for index, concept in enumerate(predicted_concepts):
        concept_name = concept["concept"]

        resolution = resolve_concept(concept_name)
        concept_id = resolution["concept_id"]

        if concept_id is None:
            concept_id = f"unmatched_{index}"

        elif concept_id in seen_concepts:
            concept_id = f"duplicate_{index}"

        else:
            seen_concepts.add(concept_id)

        mapped.append(
            {
                "concept_id": concept_id,
                "timestamp": concept["timestamp"],
                "original_concept": concept_name,
                "resolution_method": resolution["method"],
            }
        )

    return mapped


if __name__ == "__main__":

    # Step 1: Prepare the transcript
    transcript = "\n".join(
        f"[{segment['timestamp']}] {segment['text']}"
        for segment in dataset["transcript"]
    )

    # Step 2: Generate the Gemini summary
    print("Generating a live Gemini summary...", flush=True)

    summary = summarise_lecture(transcript)

    print("\nGemini summary:")
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    # Step 3: Resolve predicted concepts
    predictions = map_predictions(summary["key_concepts"])

    print("\nResolved concepts:")
    print(json.dumps(predictions, ensure_ascii=False, indent=2))

    # Step 4: Build the combined evaluation report
    report = build_evaluation_report(
        dataset["expected_concepts"],
        predictions,
        transcript_segments=dataset["transcript"],
    )

    print("\nCOMBINED LIVE EVALUATION REPORT")
    print("=" * 60)
    print(json.dumps(report, ensure_ascii=False, indent=2))

    # Step 5: Extract metrics
    concept_metrics = report["concept_evaluation"]
    timestamp_metrics = report["timestamp_evaluation"]
    validation = report["timestamp_validation"]

    # Step 6: Display performance summary
    print("\nPERFORMANCE SUMMARY")
    print("-" * 60)

    print(
        f"Concept precision: "
        f"{concept_metrics['precision']:.2%}"
    )

    print(
        f"Concept recall: "
        f"{concept_metrics['recall']:.2%}"
    )

    print(
        f"Concept F1: "
        f"{concept_metrics['f1']:.2%}"
    )

    print(
        f"Timestamp accuracy: "
        f"{timestamp_metrics['accuracy']:.2%}"
    )

    # Step 7: Validate timestamps against the source transcript
    print("\nTIMESTAMP VALIDATION")
    print("-" * 60)

    print(
        f"Valid source timestamps: "
        f"{validation['valid_count']}/{validation['total']}"
    )

    print(
        f"All timestamps valid: "
        f"{validation['all_valid']}"
    )

    if not validation["all_valid"]:
        print("\nWARNING: Some generated timestamps "
              "do not exist in the source transcript.")

        for result in validation["results"]:
            if not result["valid"]:
                print(
                    f"Invalid timestamp: {result['timestamp']} "
                    f"for concept: {result['concept']}"
                )

    print("\nEvaluation completed successfully.")
