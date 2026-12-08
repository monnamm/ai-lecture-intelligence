
from evaluation.evaluate_concepts import evaluate_concepts
from evaluation.evaluate_summaries import evaluate_timestamps
from evaluation.timestamp_validator import validate_summary_timestamps


def build_evaluation_report(
    expected_concepts,
    predicted_concepts,
    transcript_segments=None,
):
    concept_report = evaluate_concepts(
        expected_concepts,
        predicted_concepts,
    )

    timestamp_report = evaluate_timestamps(
        expected_concepts,
        predicted_concepts,
    )

    report = {
        "concept_evaluation": concept_report,
        "timestamp_evaluation": timestamp_report,
    }

    if transcript_segments is not None:
        summary = {
            "key_concepts": [
                {
                    "concept": prediction.get(
                        "original_concept",
                        prediction["concept_id"],
                    ),
                    "timestamp": prediction["timestamp"],
                }
                for prediction in predicted_concepts
            ]
        }

        report["timestamp_validation"] = (
            validate_summary_timestamps(
                summary,
                transcript_segments,
            )
        )

    return report
