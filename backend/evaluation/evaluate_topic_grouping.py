
import json

from itertools import combinations
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]

DATA_DIR = (
    BACKEND_DIR
    / "data"
    / "real_lectures"
)

BASELINE_PATH = (
    DATA_DIR
    / "topic_grouped_summary_30min_v2.json"
)

AI_PATH = (
    DATA_DIR
    / "ai_topic_grouped_summary_30min_v2.json"
)

OUTPUT_PATH = (
    DATA_DIR
    / "topic_grouping_evaluation_30min_v2.json"
)


def build_membership_map(summary):
    """
    Map each concept to its assigned section.

    Use the original concept name and timestamp
    as the shared identity across both systems.
    """

    membership = {}

    for section_index, section in enumerate(
        summary["sections"]
    ):
        for concept in section["concepts"]:
            key = (
                concept["concept"],
                concept["timestamp"],
            )

            if key in membership:
                raise ValueError(
                    f"Duplicate concept: {key}"
                )

            membership[key] = section_index

    return membership


def safe_divide(numerator, denominator):
    if denominator == 0:
        return None

    return numerator / denominator


def evaluate_grouping(baseline, prediction):
    """
    Compare two concept partitions using
    pairwise clustering agreement.
    """

    baseline_map = build_membership_map(
        baseline
    )

    prediction_map = build_membership_map(
        prediction
    )

    if set(baseline_map) != set(prediction_map):
        raise ValueError(
            "The grouping systems contain "
            "different concept sets."
        )

    concepts = sorted(baseline_map)

    true_positive = 0
    false_positive = 0
    false_negative = 0
    true_negative = 0

    for first, second in combinations(
        concepts,
        2,
    ):
        baseline_together = (
            baseline_map[first]
            == baseline_map[second]
        )

        prediction_together = (
            prediction_map[first]
            == prediction_map[second]
        )

        if baseline_together and prediction_together:
            true_positive += 1

        elif prediction_together:
            false_positive += 1

        elif baseline_together:
            false_negative += 1

        else:
            true_negative += 1

    precision = safe_divide(
        true_positive,
        true_positive + false_positive,
    )

    recall = safe_divide(
        true_positive,
        true_positive + false_negative,
    )

    f1 = safe_divide(
        2 * true_positive,
        2 * true_positive
        + false_positive
        + false_negative,
    )

    total_pairs = (
        true_positive
        + false_positive
        + false_negative
        + true_negative
    )

    rand_index = safe_divide(
        true_positive + true_negative,
        total_pairs,
    )

    return {
        "total_concepts": len(concepts),
        "baseline_sections": len(
            baseline["sections"]
        ),
        "ai_sections": len(
            prediction["sections"]
        ),
        "total_pairs": total_pairs,
        "true_positive": true_positive,
        "false_positive": false_positive,
        "false_negative": false_negative,
        "true_negative": true_negative,
        "pairwise_precision": precision,
        "pairwise_recall": recall,
        "pairwise_f1": f1,
        "rand_index": rand_index,
        "identical_partition": (
            false_positive == 0
            and false_negative == 0
        ),
    }


def main():
    baseline = json.loads(
        BASELINE_PATH.read_text(
            encoding="utf-8"
        )
    )

    prediction = json.loads(
        AI_PATH.read_text(
            encoding="utf-8"
        )
    )

    result = evaluate_grouping(
        baseline,
        prediction,
    )

    print("TOPIC GROUPING EVALUATION")
    print("=" * 60)

    print(
        "Total concepts:",
        result["total_concepts"],
    )

    print(
        "Baseline sections:",
        result["baseline_sections"],
    )

    print(
        "AI sections:",
        result["ai_sections"],
    )

    print(
        "Total concept pairs:",
        result["total_pairs"],
    )

    print("\nPAIRWISE CONFUSION MATRIX")
    print("-" * 60)

    print(
        "True positives:",
        result["true_positive"],
    )

    print(
        "False positives:",
        result["false_positive"],
    )

    print(
        "False negatives:",
        result["false_negative"],
    )

    print(
        "True negatives:",
        result["true_negative"],
    )

    print("\nAGREEMENT METRICS")
    print("-" * 60)

    for metric in (
        "pairwise_precision",
        "pairwise_recall",
        "pairwise_f1",
        "rand_index",
    ):
        value = result[metric]

        formatted = (
            f"{value:.2%}"
            if value is not None
            else "Undefined"
        )

        print(f"{metric}: {formatted}")

    print(
        "\nIdentical partition:",
        result["identical_partition"],
    )

    OUTPUT_PATH.write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"\nSaved to: {OUTPUT_PATH}")

    print(
        "Topic grouping evaluation completed."
    )


if __name__ == "__main__":
    main()
