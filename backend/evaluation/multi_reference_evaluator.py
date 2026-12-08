
from itertools import combinations
from statistics import mean

from evaluation.evaluate_topic_grouping import (
    evaluate_grouping,
    build_membership_map,
)


def partition_signature(summary: dict) -> frozenset:
    """
    Represent a partition independently of section
    titles and section ordering.
    """

    membership = build_membership_map(summary)

    return frozenset(
        frozenset((first, second))
        for first, second in combinations(membership, 2)
        if membership[first] == membership[second]
    )


def validate_references(references: list[dict]) -> None:
    """
    Validate that all references contain the same
    concepts and represent distinct partitions.
    """

    if not isinstance(references, list) or not references:
        raise ValueError(
            "At least one reference partition is required."
        )

    reference_ids = set()
    signatures = set()
    expected_concepts = None

    for reference in references:

        reference_id = reference.get("reference_id")

        if (
            not isinstance(reference_id, str)
            or not reference_id.strip()
        ):
            raise ValueError("Invalid reference ID.")

        if reference_id in reference_ids:
            raise ValueError(
                f"Duplicate reference ID: {reference_id}"
            )

        reference_ids.add(reference_id)

        rationale = reference.get("rationale")

        if (
            not isinstance(rationale, str)
            or not rationale.strip()
        ):
            raise ValueError(
                f"Missing rationale: {reference_id}"
            )

        summary = reference["summary"]

        if not summary.get("sections"):
            raise ValueError(
                f"Empty reference: {reference_id}"
            )

        if any(
            not section.get("concepts")
            for section in summary["sections"]
        ):
            raise ValueError(
                f"Empty section: {reference_id}"
            )

        membership = build_membership_map(summary)

        concept_set = set(membership)

        if len(concept_set) < 2:
            raise ValueError(
                "At least two concepts are required."
            )

        if expected_concepts is None:
            expected_concepts = concept_set

        elif concept_set != expected_concepts:
            raise ValueError(
                f"Inconsistent concept set: {reference_id}"
            )

        signature = partition_signature(summary)

        if signature in signatures:
            raise ValueError(
                f"Duplicate reference partition: {reference_id}"
            )

        signatures.add(signature)


def evaluate_against_references(
    prediction: dict,
    references: list[dict],
) -> dict:
    """
    Evaluate a prediction against every approved
    reference partition.

    The first reference is the primary reference.
    """

    validate_references(references)

    if not prediction.get("sections"):
        raise ValueError("Empty prediction.")

    if any(
        not section.get("concepts")
        for section in prediction["sections"]
    ):
        raise ValueError("Prediction contains an empty section.")

    expected_concepts = set(
        build_membership_map(
            references[0]["summary"]
        )
    )

    predicted_concepts = set(
        build_membership_map(prediction)
    )

    if predicted_concepts != expected_concepts:
        raise ValueError(
            "Prediction and references contain "
            "different concept sets."
        )

    results = []

    for reference in references:

        metrics = evaluate_grouping(
            reference["summary"],
            prediction,
        )

        results.append({
            "reference_id": reference["reference_id"],
            "rationale": reference["rationale"],
            "metrics": metrics,
        })

    primary = results[0]

    # F1 is undefined when neither partition has
    # positive pairs. Exact agreement still receives
    # a score of 1 for reference selection.
    def selection_score(result):

        metrics = result["metrics"]

        score = metrics["pairwise_f1"]

        if score is None:
            return (
                1.0
                if metrics["identical_partition"]
                else 0.0
            )

        return score

    best = max(
        results,
        key=selection_score,
    )

    scores = [
        selection_score(result)
        for result in results
    ]

    primary_f1 = selection_score(primary)

    best_f1 = selection_score(best)

    exact_matches = [
        result["reference_id"]
        for result in results
        if result["metrics"]["identical_partition"]
    ]

    primary_exact = primary["metrics"][
        "identical_partition"
    ]

    alternative_exact = (
        bool(exact_matches)
        and not primary_exact
    )

    if primary_exact:

        outcome = "primary_reference_match"

    elif alternative_exact:

        outcome = "alternative_reference_match"

    else:

        outcome = "no_exact_reference_match"

    return {
        "evaluation_method":
            "multi_reference_pairwise_evaluation",

        "reference_count": len(references),

        "total_concepts": len(expected_concepts),

        "primary_reference_id":
            primary["reference_id"],

        "best_reference_id":
            best["reference_id"],

        "primary_reference_f1": primary_f1,

        "best_reference_f1": best_f1,

        "mean_reference_f1": mean(scores),

        "minimum_reference_f1": min(scores),

        "ambiguity_adjustment_pp":
            (best_f1 - primary_f1) * 100,

        "primary_exact_match": primary_exact,

        "alternative_exact_match": alternative_exact,

        "any_exact_match": bool(exact_matches),

        "matching_reference_ids": exact_matches,

        "outcome": outcome,

        "primary_reference_metrics":
            primary["metrics"],

        "best_reference_metrics":
            best["metrics"],

        "reference_results": results,
    }
