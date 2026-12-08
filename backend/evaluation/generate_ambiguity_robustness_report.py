
import json

from collections import Counter
from itertools import combinations
from statistics import mean, pstdev

from evaluation.run_frozen_ambiguity_evaluation import (
    BACKEND_DIR,
    OUTPUT_DIR,
    EXECUTION_PATH,
    EXPECTED_MANIFEST_SHA256,
    verify_frozen_manifest,
    verify_frozen_files,
    prepare_datasets,
    discover_attempts,
    record_pointer,
    hash_file,
    load_json,
    save_json,
)

from evaluation.evaluate_topic_grouping import (
    evaluate_grouping,
)

from evaluation.multi_reference_evaluator import (
    partition_signature,
)


BASELINE = "v1_baseline"
CANDIDATE = "v3_timestamp_hidden"

CONFIGURATIONS = (
    BASELINE,
    CANDIDATE,
)

REPORT_PATH = (
    OUTPUT_DIR
    / "ambiguity_robustness_report.json"
)

DOC_PATH = (
    BACKEND_DIR.parent
    / "docs"
    / "ambiguity_robustness_evaluation.md"
)


def require(condition, message):

    if not condition:

        raise ValueError(message)


def load_verified_results():

    manifest = verify_frozen_manifest()

    verify_frozen_files(manifest)

    datasets = prepare_datasets(manifest)

    (
        grouped,
        successes,
        failures,
        interrupted,
    ) = discover_attempts(
        manifest,
        datasets,
    )

    execution = load_json(EXECUTION_PATH)

    require(
        execution["frozen_manifest_sha256"]
        == EXPECTED_MANIFEST_SHA256,
        "Execution manifest fingerprint mismatch.",
    )

    require(
        len(successes)
        == len(manifest["execution_plan"])
        == 18,
        "Incomplete experiment collection.",
    )

    expected_records = [
        record_pointer(
            successes[item["experiment_key"]]
        )
        for item in manifest["execution_plan"]
    ]

    require(
        expected_records
        == execution["selected_records"],
        "Selected result fingerprints differ.",
    )

    require(
        [record_pointer(item) for item in failures]
        == execution["failed_records"],
        "Failed attempt records differ.",
    )

    require(
        [record_pointer(item) for item in interrupted]
        == execution["interrupted_records"],
        "Interrupted attempt records differ.",
    )

    require(
        execution["acceptance_criteria"]
        == manifest["acceptance_criteria"],
        "Acceptance criteria changed.",
    )

    require(
        execution["successful_experiments"]
        == len(successes),
        "Successful experiment count differs.",
    )

    require(
        execution["failed_attempts"] == len(failures)
        and execution["interrupted_attempts"]
        == len(interrupted),
        "Attempt totals differ.",
    )

    require(
        execution["model"] == manifest["model"],
        "Model mismatch.",
    )

    records = [
        successes[item["experiment_key"]]["record"]
        for item in manifest["execution_plan"]
    ]

    return manifest, execution, records


def safe_divide(numerator, denominator):

    if denominator == 0:

        return None

    return numerator / denominator


def aggregate_pair_metrics(records, metric_key):

    totals = {
        key: sum(
            record["metrics"][metric_key][key]
            for record in records
        )
        for key in (
            "true_positive",
            "false_positive",
            "false_negative",
            "true_negative",
        )
    }

    tp = totals["true_positive"]
    fp = totals["false_positive"]
    fn = totals["false_negative"]
    tn = totals["true_negative"]

    totals.update({
        "micro_precision":
            safe_divide(tp, tp + fp),

        "micro_recall":
            safe_divide(tp, tp + fn),

        "micro_f1":
            safe_divide(
                2 * tp,
                2 * tp + fp + fn,
            ),

        "pooled_rand_index":
            safe_divide(
                tp + tn,
                tp + fp + fn + tn,
            ),

        "total_pairs":
            tp + fp + fn + tn,
    })

    return totals


def aggregate_metrics(records):

    require(
        bool(records),
        "Cannot aggregate empty records.",
    )

    strict_scores = [
        record["metrics"]["primary_reference_f1"]
        for record in records
    ]

    best_scores = [
        record["metrics"]["best_reference_f1"]
        for record in records
    ]

    outcomes = Counter(
        record["metrics"]["outcome"]
        for record in records
    )

    exact_matches = sum(
        record["metrics"]["any_exact_match"]
        for record in records
    )

    return {
        "experiments": len(records),

        "concept_instances": sum(
            record["metrics"]["total_concepts"]
            for record in records
        ),

        "mean_strict_f1":
            mean(strict_scores),

        "mean_best_f1":
            mean(best_scores),

        "minimum_strict_f1":
            min(strict_scores),

        "minimum_best_f1":
            min(best_scores),

        "strict_f1_standard_deviation":
            pstdev(strict_scores),

        "best_f1_standard_deviation":
            pstdev(best_scores),

        "mean_ambiguity_adjustment_pp":
            mean(
                record["metrics"][
                    "ambiguity_adjustment_pp"
                ]
                for record in records
            ),

        "primary_exact_matches":
            outcomes["primary_reference_match"],

        "alternative_exact_matches":
            outcomes["alternative_reference_match"],

        "no_exact_matches":
            outcomes["no_exact_reference_match"],

        "any_exact_matches":
            exact_matches,

        "exact_match_rate":
            exact_matches / len(records),

        "mean_concept_retention":
            mean(
                record["integrity"]["concept_retention"]
                for record in records
            ),

        "mean_latency_seconds":
            mean(
                record["processing_time_seconds"]
                for record in records
            ),

        "strict_pair_metrics":
            aggregate_pair_metrics(
                records,
                "primary_reference_metrics",
            ),

        "best_pair_metrics":
            aggregate_pair_metrics(
                records,
                "best_reference_metrics",
            ),
    }


def compare_configurations(records):

    result = {}

    for configuration in CONFIGURATIONS:

        selected = [
            record
            for record in records
            if record["configuration"]
            == configuration
        ]

        result[configuration] = (
            aggregate_metrics(selected)
        )

    baseline = result[BASELINE]
    candidate = result[CANDIDATE]

    result["strict_difference_pp"] = 100 * (
        candidate["mean_strict_f1"]
        - baseline["mean_strict_f1"]
    )

    result["best_difference_pp"] = 100 * (
        candidate["mean_best_f1"]
        - baseline["mean_best_f1"]
    )

    return result


def analyse_subjects(records):

    subjects = sorted({
        record["subject"]
        for record in records
    })

    return {
        subject: compare_configurations([
            record
            for record in records
            if record["subject"] == subject
        ])
        for subject in subjects
    }


def analyse_consistency(records):

    results = {}

    for configuration in CONFIGURATIONS:

        selected = [
            record
            for record in records
            if record["configuration"]
            == configuration
        ]

        dataset_keys = sorted({
            record["dataset_key"]
            for record in selected
        })

        comparisons = []
        subject_results = {}

        for dataset_key in dataset_keys:

            runs = [
                record
                for record in selected
                if record["dataset_key"]
                == dataset_key
            ]

            require(
                len(runs) == 3,
                "Unexpected repetition count.",
            )

            signatures = {
                partition_signature(
                    record["prediction"]
                )
                for record in runs
            }

            pair_results = []

            for first, second in combinations(
                runs, 2
            ):

                metrics = evaluate_grouping(
                    first["prediction"],
                    second["prediction"],
                )

                score = metrics["pairwise_f1"]

                if score is None:

                    score = (
                        1.0
                        if metrics["identical_partition"]
                        else 0.0
                    )

                pair_results.append({
                    "first_repetition":
                        first["repetition"],

                    "second_repetition":
                        second["repetition"],

                    "pairwise_f1": score,

                    "identical_partition":
                        metrics["identical_partition"],
                })

            comparisons.extend(pair_results)

            subject_results[dataset_key] = {
                "subject": runs[0]["subject"],

                "runs": len(runs),

                "distinct_partitions":
                    len(signatures),

                "mean_inter_run_f1":
                    mean(
                        item["pairwise_f1"]
                        for item in pair_results
                    ),

                "comparisons": pair_results,
            }

        results[configuration] = {
            "total_comparisons":
                len(comparisons),

            "mean_inter_run_f1":
                mean(
                    item["pairwise_f1"]
                    for item in comparisons
                ),

            "identical_partition_comparisons":
                sum(
                    item["identical_partition"]
                    for item in comparisons
                ),

            "subjects": subject_results,
        }

    return results


def extract_sections(summary):

    return [
        {
            "title": section["title"],

            "concept_ids": [
                concept["concept_id"]
                for concept in section["concepts"]
            ],

            "concepts": [
                concept["concept"]
                for concept in section["concepts"]
            ],
        }
        for section in summary["sections"]
    ]


def extract_membership_pairs(summary):

    pairs = set()

    for section in summary["sections"]:

        ids = sorted(
            concept["concept_id"]
            for concept in section["concepts"]
        )

        pairs.update(
            combinations(ids, 2)
        )

    return pairs


def analyse_reference_errors(records):

    results = []

    for record in records:

        metrics = record["metrics"]

        if metrics["any_exact_match"]:

            continue

        best_reference = next(
            reference
            for reference in record["references"]
            if reference["reference_id"]
            == metrics["best_reference_id"]
        )

        prediction = record["prediction"]

        reference_summary = (
            best_reference["summary"]
        )

        predicted_pairs = (
            extract_membership_pairs(prediction)
        )

        reference_pairs = (
            extract_membership_pairs(
                reference_summary
            )
        )

        names = {
            concept["concept_id"]:
                concept["concept"]
            for section in prediction["sections"]
            for concept in section["concepts"]
        }

        def describe_pairs(pairs):

            return [
                {
                    "concept_ids": list(pair),

                    "concepts": [
                        names[concept_id]
                        for concept_id in pair
                    ],
                }
                for pair in sorted(pairs)
            ]

        false_positives = describe_pairs(
            predicted_pairs - reference_pairs
        )

        false_negatives = describe_pairs(
            reference_pairs - predicted_pairs
        )

        require(
            len(false_positives)
            == metrics["best_reference_metrics"][
                "false_positive"
            ],
            "False-positive count mismatch.",
        )

        require(
            len(false_negatives)
            == metrics["best_reference_metrics"][
                "false_negative"
            ],
            "False-negative count mismatch.",
        )

        results.append({
            "experiment_key":
                record["experiment_key"],

            "subject": record["subject"],

            "configuration":
                record["configuration"],

            "repetition":
                record["repetition"],

            "strict_f1":
                metrics["primary_reference_f1"],

            "best_f1":
                metrics["best_reference_f1"],

            "best_reference_id":
                metrics["best_reference_id"],

            "reference_sections":
                extract_sections(reference_summary),

            "predicted_sections":
                extract_sections(prediction),

            "false_positive_pairs":
                false_positives,

            "false_negative_pairs":
                false_negatives,
        })

    return results


def evaluate_acceptance(
    manifest,
    records,
    comparison,
):

    criteria = manifest["acceptance_criteria"]

    checks = []

    def add(name, observed, required, passed):

        checks.append({
            "criterion": name,
            "observed": observed,
            "required": required,
            "passed": bool(passed),
        })

    add(
        "Successful experiments",
        len(records),
        criteria["required_successful_experiments"],
        len(records)
        == criteria["required_successful_experiments"],
    )

    retention = min(
        record["integrity"]["concept_retention"]
        for record in records
    )

    add(
        "Minimum concept retention",
        retention,
        criteria["required_concept_retention"],
        retention
        >= criteria["required_concept_retention"],
    )

    integrity_checks = (
        (
            "Missing concepts",
            "missing_ids",
            "maximum_missing_concepts",
        ),
        (
            "Unknown concepts",
            "unknown_ids",
            "maximum_unknown_concepts",
        ),
        (
            "Duplicate concepts",
            "duplicate_concepts",
            "maximum_duplicate_concepts",
        ),
        (
            "Modified concept records",
            "modified_concept_records",
            "maximum_modified_records",
        ),
    )

    for name, field, criterion_key in (
        integrity_checks
    ):

        values = [
            record["integrity"][field]
            for record in records
        ]

        observed = sum(
            len(value)
            if isinstance(value, list)
            else value
            for value in values
        )

        required = criteria[criterion_key]

        add(
            name,
            observed,
            required,
            observed <= required,
        )

    candidate_f1 = comparison[CANDIDATE][
        "mean_best_f1"
    ]

    add(
        "Candidate mean best-reference F1",
        candidate_f1,
        criteria["minimum_candidate_mean_best_f1"],
        candidate_f1
        >= criteria["minimum_candidate_mean_best_f1"],
    )

    degradation = max(
        0.0,
        -comparison["best_difference_pp"],
    )

    add(
        "Candidate degradation in percentage points",
        degradation,
        criteria["maximum_candidate_degradation_pp"],
        degradation
        <= criteria["maximum_candidate_degradation_pp"],
    )

    # These checks have already been executed by
    # verify_frozen_manifest and verify_frozen_files.
    # Failure would prevent report generation.

    add(
        "Frozen fingerprint integrity",
        True,
        criteria["required_fingerprint_integrity"],
        True,
    )

    add(
        "Reference isolation preflight",
        True,
        criteria["required_reference_isolation"],
        True,
    )

    return {
        "checks": checks,

        "checks_passed":
            sum(item["passed"] for item in checks),

        "total_checks":
            len(checks),

        "aggregate_acceptance_passed":
            all(item["passed"] for item in checks),
    }


def build_report():

    (
        manifest,
        execution,
        records,
    ) = load_verified_results()

    comparison = compare_configurations(records)

    subjects = analyse_subjects(records)

    consistency = analyse_consistency(records)

    errors = analyse_reference_errors(records)

    acceptance = evaluate_acceptance(
        manifest,
        records,
        comparison,
    )

    return {
        "experiment_type":
            "semantic_ambiguity_robustness",

        "model": manifest["model"],

        "frozen_at": manifest["frozen_at"],

        "execution_completed_at":
            execution["completed_at"],

        "frozen_manifest_sha256":
            EXPECTED_MANIFEST_SHA256,

        "execution_manifest_sha256":
            hash_file(EXECUTION_PATH),

        "successful_experiments":
            len(records),

        "failed_attempts":
            execution["failed_attempts"],

        "interrupted_attempts":
            execution["interrupted_attempts"],

        "concept_instances":
            sum(
                record["metrics"]["total_concepts"]
                for record in records
            ),

        "evaluated_pairs":
            execution["evaluated_pairs"],

        "reference_pair_comparisons":
            execution["reference_pair_comparisons"],

        "configurations": {
            configuration:
                comparison[configuration]
            for configuration in CONFIGURATIONS
        },

        "strict_difference_pp":
            comparison["strict_difference_pp"],

        "best_difference_pp":
            comparison["best_difference_pp"],

        "subject_results":
            subjects,

        "inter_run_consistency":
            consistency,

        "nonexact_experiments":
            errors,

        "acceptance_criteria":
            manifest["acceptance_criteria"],

        "acceptance":
            acceptance,

        "academic_review":
            manifest["academic_review"],

        "experiment_records":
            execution["selected_records"],

        "limitations":
            manifest["limitations"] + [
                "Best-reference metrics select the "
                "highest-scoring frozen reference "
                "separately for each prediction.",

                "A nonexact prediction is not "
                "necessarily academically invalid.",

                "Logical attempt counts do not "
                "capture internal API retries.",

                "Latency includes internal service "
                "retry delays where applicable.",
            ],

        "production_configuration_selected":
            False,
    }


def percentage(value):

    return f"{value:.2%}"


def build_markdown(report):

    baseline = report["configurations"][BASELINE]

    candidate = report["configurations"][CANDIDATE]

    lines = [
        "# Semantic Ambiguity Robustness Evaluation",
        "",
        "## Experimental design",
        "",
        f"- Model: `{report['model']}`",
        "- Three synthetic academic benchmarks.",
        "- Two frozen reference partitions per benchmark.",
        "- Two prompt configurations.",
        "- Three repetitions per configuration and subject.",
        f"- Successful experiments: {report['successful_experiments']}.",
        f"- Concept instances: {report['concept_instances']}.",
        f"- Pairwise decisions: {report['evaluated_pairs']}.",
        f"- Reference pair comparisons: {report['reference_pair_comparisons']}.",
        "",
        "## Overall performance",
        "",
        "| Metric | V1 baseline | V3 candidate |",
        "|---|---:|---:|",
    ]

    metrics = (
        ("Mean strict F1", "mean_strict_f1"),
        ("Mean best-reference F1", "mean_best_f1"),
        ("Minimum best-reference F1", "minimum_best_f1"),
        ("Exact match rate", "exact_match_rate"),
        ("Concept retention", "mean_concept_retention"),
    )

    for label, key in metrics:

        lines.append(
            f"| {label} | "
            f"{percentage(baseline[key])} | "
            f"{percentage(candidate[key])} |"
        )

    for label, key in (
        ("Primary exact matches", "primary_exact_matches"),
        ("Alternative exact matches", "alternative_exact_matches"),
        ("No exact match", "no_exact_matches"),
    ):

        lines.append(
            f"| {label} | "
            f"{baseline[key]} | "
            f"{candidate[key]} |"
        )

    lines.extend([
        f"| Mean ambiguity adjustment | "
        f"{baseline['mean_ambiguity_adjustment_pp']:.2f} pp | "
        f"{candidate['mean_ambiguity_adjustment_pp']:.2f} pp |",

        f"| Mean latency | "
        f"{baseline['mean_latency_seconds']:.3f} s | "
        f"{candidate['mean_latency_seconds']:.3f} s |",

        "",
        f"Mean best-reference F1 difference: "
        f"**{report['best_difference_pp']:+.2f} pp**.",
        "",
        "## Subject-level results",
        "",
        "| Subject | V1 best F1 | V3 best F1 | Difference |",
        "|---|---:|---:|---:|",
    ])

    for subject, result in (
        report["subject_results"].items()
    ):

        lines.append(
            f"| {subject} | "
            f"{percentage(result[BASELINE]['mean_best_f1'])} | "
            f"{percentage(result[CANDIDATE]['mean_best_f1'])} | "
            f"{result['best_difference_pp']:+.2f} pp |"
        )

    lines.extend([
        "",
        "## Pairwise error analysis",
        "",
        "| Configuration | Reference | FP | FN | Micro F1 |",
        "|---|---|---:|---:|---:|",
    ])

    for configuration in CONFIGURATIONS:

        result = report["configurations"][
            configuration
        ]

        for label, key in (
            ("Primary", "strict_pair_metrics"),
            ("Best", "best_pair_metrics"),
        ):

            pair_metrics = result[key]

            lines.append(
                f"| {configuration} | {label} | "
                f"{pair_metrics['false_positive']} | "
                f"{pair_metrics['false_negative']} | "
                f"{percentage(pair_metrics['micro_f1'])} |"
            )

    lines.extend([
        "",
        "## Inter-run consistency",
        "",
        "| Configuration | Mean inter-run F1 | Identical partitions |",
        "|---|---:|---:|",
    ])

    for configuration, result in (
        report["inter_run_consistency"].items()
    ):

        lines.append(
            f"| {configuration} | "
            f"{percentage(result['mean_inter_run_f1'])} | "
            f"{result['identical_partition_comparisons']}/"
            f"{result['total_comparisons']} |"
        )

    lines.extend([
        "",
        "## Nonexact predictions",
        "",
    ])

    for error in report["nonexact_experiments"]:

        lines.extend([
            f"### {error['experiment_key']}",
            "",
            f"- Strict F1: {percentage(error['strict_f1'])}",
            f"- Best F1: {percentage(error['best_f1'])}",
            f"- Best reference: {error['best_reference_id']}",
            f"- False-positive pairs: {len(error['false_positive_pairs'])}",
            f"- False-negative pairs: {len(error['false_negative_pairs'])}",
            "",
        ])

    lines.extend([
        "## Predefined acceptance criteria",
        "",
        "| Criterion | Observed | Required | Status |",
        "|---|---:|---:|---|",
    ])

    for check in report["acceptance"]["checks"]:

        status = (
            "PASS"
            if check["passed"]
            else "FAIL"
        )

        lines.append(
            f"| {check['criterion']} | "
            f"{check['observed']} | "
            f"{check['required']} | {status} |"
        )

    lines.extend([
        "",
        "## Limitations",
        "",
    ])

    lines.extend(
        f"- {limitation}"
        for limitation in report["limitations"]
    )

    lines.extend([
        "",
        "## Reproducibility",
        "",
        "Frozen manifest SHA-256:",
        "",
        f"`{report['frozen_manifest_sha256']}`",
        "",
        "The evaluation was generated offline from "
        "validated, previously saved predictions.",
        "",
        "Independent expert review was not performed.",
        "",
        "No production configuration was selected "
        "automatically by this evaluation.",
        "",
    ])

    return "\n".join(lines)


def print_report(report):

    print("\nOVERALL CONFIGURATION PERFORMANCE")
    print("=" * 75)

    for configuration in CONFIGURATIONS:

        result = report["configurations"][
            configuration
        ]

        print(f"\n{configuration}")

        print(
            "Mean strict F1:",
            percentage(result["mean_strict_f1"]),
        )

        print(
            "Mean best F1:",
            percentage(result["mean_best_f1"]),
        )

        print(
            "Primary exact matches:",
            result["primary_exact_matches"],
        )

        print(
            "Alternative exact matches:",
            result["alternative_exact_matches"],
        )

        print(
            "No exact match:",
            result["no_exact_matches"],
        )

        print(
            "Best-reference micro F1:",
            percentage(
                result["best_pair_metrics"]["micro_f1"]
            ),
        )

        print(
            "Mean ambiguity adjustment:",
            f"{result['mean_ambiguity_adjustment_pp']:.2f} pp",
        )

        print(
            "Mean latency:",
            f"{result['mean_latency_seconds']:.3f}s",
        )

    print("\nSUBJECT-LEVEL PERFORMANCE")
    print("=" * 75)

    for subject, result in (
        report["subject_results"].items()
    ):

        print(
            f"{subject}: "
            f"V1={percentage(result[BASELINE]['mean_best_f1'])} | "
            f"V3={percentage(result[CANDIDATE]['mean_best_f1'])} | "
            f"Difference={result['best_difference_pp']:+.2f} pp"
        )

    print("\nINTER-RUN CONSISTENCY")
    print("=" * 75)

    for configuration, result in (
        report["inter_run_consistency"].items()
    ):

        print(
            f"{configuration}: "
            f"Mean F1={percentage(result['mean_inter_run_f1'])} | "
            f"Identical partitions="
            f"{result['identical_partition_comparisons']}/"
            f"{result['total_comparisons']}"
        )

    print("\nNONEXACT PREDICTIONS")
    print("=" * 75)

    for error in report["nonexact_experiments"]:

        print(
            f"{error['experiment_key']} | "
            f"Best F1={percentage(error['best_f1'])} | "
            f"FP={len(error['false_positive_pairs'])} | "
            f"FN={len(error['false_negative_pairs'])}"
        )

    print("\nACCEPTANCE CRITERIA")
    print("=" * 75)

    for check in report["acceptance"]["checks"]:

        status = (
            "PASS"
            if check["passed"]
            else "FAIL"
        )

        print(
            f"[{status}] {check['criterion']} | "
            f"Observed: {check['observed']} | "
            f"Required: {check['required']}"
        )

    print("\nFINAL EVALUATION")
    print("=" * 75)

    print(
        "Best-reference improvement:",
        f"{report['best_difference_pp']:+.2f} pp",
    )

    print(
        "Acceptance checks:",
        f"{report['acceptance']['checks_passed']}/"
        f"{report['acceptance']['total_checks']}",
    )

    print(
        "Aggregate acceptance passed:",
        report["acceptance"][
            "aggregate_acceptance_passed"
        ],
    )

    print(
        "Nonexact predictions:",
        len(report["nonexact_experiments"]),
    )

    print("API requests: 0")

    print(
        "Production configuration selected: False"
    )


def main():

    print("SEMANTIC AMBIGUITY ROBUSTNESS REPORT")
    print("=" * 75)

    report = build_report()

    save_json(REPORT_PATH, report)

    DOC_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    DOC_PATH.write_text(
        build_markdown(report),
        encoding="utf-8",
    )

    print_report(report)

    print("\nJSON report:")
    print(REPORT_PATH)

    print("\nMarkdown report:")
    print(DOC_PATH)

    print("\nReport SHA-256:")
    print(hash_file(REPORT_PATH))

    print("\nAmbiguity robustness report generated.")


if __name__ == "__main__":

    main()
