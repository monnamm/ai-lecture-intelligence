
import json

from collections import Counter, defaultdict
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]

REPORT_PATH = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "ambiguity_robustness"
    / "ambiguity_robustness_report.json"
)


def load_report():

    with REPORT_PATH.open(
        "r",
        encoding="utf-8",
    ) as file:

        return json.load(file)


def print_sections(sections):

    for index, section in enumerate(
        sections,
        start=1,
    ):

        print(
            f"\n  Section {index}: "
            f"{section['title']}"
        )

        for concept_id, concept in zip(
            section["concept_ids"],
            section["concepts"],
        ):

            print(
                f"    {concept_id}: {concept}"
            )


def classify_error(error):

    fp = len(
        error["false_positive_pairs"]
    )

    fn = len(
        error["false_negative_pairs"]
    )

    if fp > 0 and fn == 0:

        return "excessive_merging"

    if fn > 0 and fp == 0:

        return "excessive_separation"

    if fp > 0 and fn > 0:

        return "mixed_grouping_disagreement"

    return "no_pairwise_disagreement"


def print_pairs(pairs):

    if not pairs:

        print("  None")

        return

    for pair in pairs:

        first_id, second_id = (
            pair["concept_ids"]
        )

        first_name, second_name = (
            pair["concepts"]
        )

        print(
            f"  {first_id} — {second_id}: "
            f"{first_name} | {second_name}"
        )


def inspect_errors(report):

    errors = report["nonexact_experiments"]

    failure_types = Counter()

    concept_errors = Counter()

    pair_errors = Counter()

    subject_errors = defaultdict(Counter)

    total_fp = 0
    total_fn = 0

    for index, error in enumerate(
        errors,
        start=1,
    ):

        error_type = classify_error(error)

        failure_types[error_type] += 1

        fp = len(
            error["false_positive_pairs"]
        )

        fn = len(
            error["false_negative_pairs"]
        )

        total_fp += fp
        total_fn += fn

        subject = error["subject"]

        subject_errors[subject]["runs"] += 1
        subject_errors[subject]["fp"] += fp
        subject_errors[subject]["fn"] += fn

        print("\n" + "=" * 75)

        print(
            f"NONEXACT PREDICTION "
            f"{index}/{len(errors)}"
        )

        print("=" * 75)

        print(
            "Experiment:",
            error["experiment_key"],
        )

        print("Subject:", subject)

        print(
            "Strict F1:",
            f"{error['strict_f1']:.2%}",
        )

        print(
            "Best F1:",
            f"{error['best_f1']:.2%}",
        )

        print(
            "Best reference:",
            error["best_reference_id"],
        )

        print(
            "Failure pattern:",
            error_type,
        )

        print(
            "\nBEST-MATCHING REFERENCE"
        )

        print_sections(
            error["reference_sections"]
        )

        print("\nMODEL PREDICTION")

        print_sections(
            error["predicted_sections"]
        )

        print(
            f"\nFALSE-POSITIVE PAIRS ({fp})"
        )

        print_pairs(
            error["false_positive_pairs"]
        )

        print(
            f"\nFALSE-NEGATIVE PAIRS ({fn})"
        )

        print_pairs(
            error["false_negative_pairs"]
        )

        for error_label, field in (
            ("FP", "false_positive_pairs"),
            ("FN", "false_negative_pairs"),
        ):

            for pair in error[field]:

                names = pair["concepts"]

                pair_key = (
                    subject,
                    error_label,
                    *sorted(names),
                )

                pair_errors[pair_key] += 1

                for name in names:

                    concept_errors[
                        (subject, name)
                    ] += 1

    print("\n" + "=" * 75)

    print("FAILURE PATTERN SUMMARY")

    print("=" * 75)

    for error_type, count in (
        failure_types.most_common()
    ):

        print(f"{error_type}: {count}")

    print("\nSUBJECT ERROR DISTRIBUTION")

    for subject, counts in (
        subject_errors.items()
    ):

        print(
            f"{subject}: "
            f"runs={counts['runs']} | "
            f"FP={counts['fp']} | "
            f"FN={counts['fn']}"
        )

    print("\nMOST FREQUENT CONCEPT DISAGREEMENTS")

    for (
        subject,
        concept,
    ), count in concept_errors.most_common(15):

        print(
            f"{subject} | "
            f"{concept}: {count}"
        )

    print("\nREPEATED PAIRWISE DISAGREEMENTS")

    repeated_pairs = 0

    for key, count in pair_errors.most_common():

        if count < 2:

            continue

        subject, error_label, first, second = key

        repeated_pairs += 1

        print(
            f"{subject} | {error_label} | "
            f"{first} — {second} | "
            f"Occurrences: {count}"
        )

    if repeated_pairs == 0:

        print("None")

    print("\nFINAL ERROR ANALYSIS")

    print("=" * 75)

    print(
        "Nonexact predictions:",
        len(errors),
    )

    print(
        "Total false-positive pairs:",
        total_fp,
    )

    print(
        "Total false-negative pairs:",
        total_fn,
    )

    print(
        "Total pairwise disagreements:",
        total_fp + total_fn,
    )

    print(
        "Repeated distinct pair disagreements:",
        repeated_pairs,
    )

    print("API requests: 0")
    print("Source files modified: 0")
    print("Report files modified: 0")

    print(
        "\nNote: disagreements are measured "
        "against frozen references, not "
        "independent academic ground truth."
    )


def main():

    print("SEMANTIC AMBIGUITY ERROR INSPECTION")

    print("=" * 75)

    report = load_report()

    inspect_errors(report)


if __name__ == "__main__":

    main()
