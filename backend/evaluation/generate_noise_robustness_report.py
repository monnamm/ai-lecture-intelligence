
import math
import statistics

from pathlib import Path
from collections import Counter
from itertools import combinations

from evaluation.run_frozen_noise_evaluation import (
    BACKEND_DIR,
    OUTPUT_DIR,
    EXECUTION_PATH,
    CHECKPOINT_PATH,
    EXPECTED_MANIFEST_SHA256,
    verify_frozen_manifest,
    verify_frozen_files,
    build_execution_plan,
    discover_saved_attempts,
    validate_success,
    load_json,
    hash_file,
    save_json,
)


PROJECT_DIR = BACKEND_DIR.parent

REPORT_PATH = (
    OUTPUT_DIR / "noise_robustness_report.json"
)

MARKDOWN_PATH = (
    PROJECT_DIR
    / "docs"
    / "noise_robustness_evaluation.md"
)

BASELINE = "v1_baseline"

CANDIDATE = "v3_timestamp_hidden"

CONFIGURATIONS = (
    BASELINE,
    CANDIDATE,
)

NOISE_LEVELS = (
    "clean",
    "light",
    "moderate",
    "heavy",
)


def safe_divide(numerator, denominator):

    if denominator == 0:
        return None

    return numerator / denominator


def percentage(value):

    if value is None:
        return "N/A"

    return f"{value:.2%}"


def load_validated_records():

    manifest = verify_frozen_manifest()

    plan = build_execution_plan(manifest)

    execution = load_json(EXECUTION_PATH)

    checkpoint = load_json(CHECKPOINT_PATH)

    execution_hash = hash_file(EXECUTION_PATH)

    assert execution["frozen_manifest_sha256"] == (
        EXPECTED_MANIFEST_SHA256
    )

    assert checkpoint["frozen_manifest_sha256"] == (
        EXPECTED_MANIFEST_SHA256
    )

    assert execution["model"] == manifest["model"]

    assert execution["frozen_at"] == manifest["frozen_at"]

    assert execution["acceptance_criteria"] == (
        manifest["acceptance_criteria"]
    )

    successes, failures, interrupted = (
        discover_saved_attempts(plan, manifest)
    )

    assert len(successes) == 60

    assert execution["successful_experiments"] == 60

    assert checkpoint["successful_experiments"] == 60

    assert checkpoint["remaining_experiments"] == 0

    assert set(checkpoint["completed_keys"]) == (
        set(successes)
    )

    assert not checkpoint["pending_keys"]

    assert execution["failed_records"] == failures

    assert execution["interrupted_records"] == interrupted

    assert execution["failed_attempts"] == len(failures)

    assert execution["interrupted_attempts"] == (
        len(interrupted)
    )

    selected = {
        record["experiment_key"]: record
        for record in execution["selected_records"]
    }

    assert len(execution["selected_records"]) == 60

    assert set(selected) == set(successes)

    records = []

    print("\nVALIDATING EXPERIMENT RECORDS")
    print("=" * 60)

    for item in plan:

        key = item["key"]

        saved = successes[key]

        selection = selected[key]

        assert saved["attempt_id"] == (
            selection["attempt_id"]
        )

        assert saved["result_path"] == (
            selection["result_path"]
        )

        assert saved["result_sha256"] == (
            selection["result_sha256"]
        )

        path = BACKEND_DIR / saved["result_path"]

        assert hash_file(path) == (
            saved["result_sha256"]
        )

        result = saved["result"]

        metrics = validate_success(
            result,
            item,
            manifest,
        )

        entry = item["entry"]

        records.append({
            "experiment_key": key,
            "dataset_name": entry["dataset_name"],
            "dataset_key": entry["dataset_key"],
            "subject": entry["subject"],
            "noise_level": entry["noise_level"],
            "seed": entry["seed"],
            "target_noise_rate":
                entry["target_noise_rate"],
            "realised_noise_rate":
                entry["realised_noise_rate"],
            "configuration": item["configuration"],
            "attempt_id": saved["attempt_id"],
            "result_path": saved["result_path"],
            "result_sha256": saved["result_sha256"],
            "metrics": metrics,
            "integrity": result["integrity"],
            "processing_time_seconds":
                result["processing_time_seconds"],
            "reference": result["reference"],
            "prediction": result["prediction"],
        })

        print(
            f"[PASS] {key} | "
            f"F1: {metrics['pairwise_f1']:.2%}"
        )

    assert sum(
        r["metrics"]["total_concepts"]
        for r in records
    ) == execution["concept_instances"] == 560

    assert sum(
        r["metrics"]["total_pairs"]
        for r in records
    ) == execution["evaluated_pairs"] == 2340

    verify_frozen_files(manifest)

    assert hash_file(EXECUTION_PATH) == execution_hash

    return manifest, execution, records


def aggregate_metrics(records):

    if not records:
        raise ValueError("Cannot aggregate empty records.")

    metrics = [
        record["metrics"]
        for record in records
    ]

    f1_scores = [
        item["pairwise_f1"]
        for item in metrics
    ]

    assert all(
        score is not None
        and math.isfinite(score)
        and 0 <= score <= 1
        for score in f1_scores
    )

    tp = sum(m["true_positive"] for m in metrics)

    fp = sum(m["false_positive"] for m in metrics)

    fn = sum(m["false_negative"] for m in metrics)

    tn = sum(m["true_negative"] for m in metrics)

    total_pairs = sum(
        m["total_pairs"] for m in metrics
    )

    assert tp + fp + fn + tn == total_pairs

    exact_matches = sum(
        bool(m["identical_partition"])
        for m in metrics
    )

    return {
        "experiments": len(records),

        "concept_instances": sum(
            m["total_concepts"] for m in metrics
        ),

        "total_pairs": total_pairs,

        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "true_negative": tn,

        "mean_f1": statistics.mean(f1_scores),

        "minimum_f1": min(f1_scores),

        "maximum_f1": max(f1_scores),

        "f1_standard_deviation":
            statistics.pstdev(f1_scores),

        "micro_precision":
            safe_divide(tp, tp + fp),

        "micro_recall":
            safe_divide(tp, tp + fn),

        "micro_f1":
            safe_divide(2 * tp, 2 * tp + fp + fn),

        "pooled_rand_index":
            safe_divide(tp + tn, total_pairs),

        "exact_partition_matches": exact_matches,

        "exact_partition_rate":
            exact_matches / len(records),

        "mean_concept_retention": statistics.mean(
            r["integrity"]["concept_retention"]
            for r in records
        ),

        "mean_latency_seconds": statistics.mean(
            r["processing_time_seconds"]
            for r in records
        ),

        "mean_realised_noise_rate": statistics.mean(
            r["realised_noise_rate"]
            for r in records
        ),
    }


def filter_records(records, **conditions):

    return [
        record
        for record in records
        if all(
            record[key] == value
            for key, value in conditions.items()
        )
    ]


def compare_configurations(records):

    comparison = {}

    for configuration in CONFIGURATIONS:

        comparison[configuration] = aggregate_metrics(
            filter_records(
                records,
                configuration=configuration,
            )
        )

    baseline = comparison[BASELINE]

    candidate = comparison[CANDIDATE]

    comparison["candidate_difference_pp"] = (
        candidate["mean_f1"]
        - baseline["mean_f1"]
    ) * 100

    return comparison


def build_noise_analysis(records):

    analysis = {}

    for level in NOISE_LEVELS:

        analysis[level] = compare_configurations(
            filter_records(
                records,
                noise_level=level,
            )
        )

    for configuration in CONFIGURATIONS:

        clean_f1 = analysis["clean"][
            configuration
        ]["mean_f1"]

        for level in NOISE_LEVELS:

            current = analysis[level][configuration]

            current["degradation_from_clean_pp"] = (
                clean_f1 - current["mean_f1"]
            ) * 100

    return analysis


def build_subject_analysis(records):

    subjects = sorted({
        record["subject"]
        for record in records
    })

    return {
        subject: compare_configurations(
            filter_records(
                records,
                subject=subject,
            )
        )
        for subject in subjects
    }


def build_subject_noise_analysis(records):

    subjects = sorted({
        record["subject"]
        for record in records
    })

    return {
        subject: {
            level: compare_configurations(
                filter_records(
                    records,
                    subject=subject,
                    noise_level=level,
                )
            )
            for level in NOISE_LEVELS
        }
        for subject in subjects
    }


def build_paired_comparison(records):

    pairs = {}

    for record in records:

        name = record["dataset_name"]

        configuration = record["configuration"]

        pair = pairs.setdefault(name, {})

        assert configuration not in pair

        pair[configuration] = record

    assert len(pairs) == 30

    comparisons = []

    outcomes = Counter()

    for name, pair in sorted(pairs.items()):

        assert set(pair) == set(CONFIGURATIONS)

        baseline = pair[BASELINE]

        candidate = pair[CANDIDATE]

        v1_f1 = baseline["metrics"]["pairwise_f1"]

        v3_f1 = candidate["metrics"]["pairwise_f1"]

        difference = (v3_f1 - v1_f1) * 100

        if math.isclose(
            difference, 0, abs_tol=1e-9
        ):
            outcome = "tie"

        elif difference > 0:
            outcome = "candidate_win"

        else:
            outcome = "baseline_win"

        outcomes[outcome] += 1

        comparisons.append({
            "dataset_name": name,
            "subject": baseline["subject"],
            "noise_level": baseline["noise_level"],
            "seed": baseline["seed"],
            "baseline_f1": v1_f1,
            "candidate_f1": v3_f1,
            "difference_pp": difference,
            "outcome": outcome,
        })

    return {
        "paired_datasets": len(pairs),
        "candidate_wins": outcomes["candidate_win"],
        "baseline_wins": outcomes["baseline_win"],
        "ties": outcomes["tie"],
        "mean_difference_pp": statistics.mean(
            item["difference_pp"]
            for item in comparisons
        ),
        "comparisons": comparisons,
    }


def build_membership(summary):

    membership = {}

    concepts = {}

    for index, section in enumerate(
        summary["sections"]
    ):

        for concept in section["concepts"]:

            concept_id = concept["concept_id"]

            assert concept_id not in membership

            membership[concept_id] = index

            concepts[concept_id] = concept["concept"]

    return membership, concepts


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


def analyse_errors(records):

    errors = []

    for record in records:

        metrics = record["metrics"]

        if metrics["identical_partition"]:
            continue

        reference, concepts = build_membership(
            record["reference"]
        )

        prediction, predicted_concepts = (
            build_membership(
                record["prediction"]
            )
        )

        assert concepts == predicted_concepts

        false_positive_pairs = []

        false_negative_pairs = []

        for first, second in combinations(
            sorted(reference),
            2,
        ):

            reference_same = (
                reference[first] == reference[second]
            )

            prediction_same = (
                prediction[first] == prediction[second]
            )

            pair = {
                "concept_ids": [first, second],
                "concepts": [
                    concepts[first],
                    concepts[second],
                ],
            }

            if prediction_same and not reference_same:

                false_positive_pairs.append(pair)

            elif reference_same and not prediction_same:

                false_negative_pairs.append(pair)

        assert len(false_positive_pairs) == (
            metrics["false_positive"]
        )

        assert len(false_negative_pairs) == (
            metrics["false_negative"]
        )

        errors.append({
            "experiment_key":
                record["experiment_key"],

            "subject": record["subject"],

            "noise_level": record["noise_level"],

            "seed": record["seed"],

            "configuration":
                record["configuration"],

            "pairwise_f1":
                metrics["pairwise_f1"],

            "reference_sections":
                extract_sections(record["reference"]),

            "predicted_sections":
                extract_sections(record["prediction"]),

            "false_positive_pairs":
                false_positive_pairs,

            "false_negative_pairs":
                false_negative_pairs,
        })

    return sorted(
        errors,
        key=lambda item: item["pairwise_f1"],
    )


def evaluate_acceptance(
    manifest,
    records,
    noise_analysis,
):

    criteria = manifest["acceptance_criteria"]

    checks = []

    def add_check(name, observed, required, passed):

        checks.append({
            "criterion": name,
            "observed": observed,
            "required": required,
            "passed": bool(passed),
        })

    required_runs = criteria[
        "required_successful_experiments"
    ]

    add_check(
        "successful_experiments",
        len(records),
        required_runs,
        len(records) == required_runs,
    )

    retention = min(
        r["integrity"]["concept_retention"]
        for r in records
    )

    required_retention = criteria[
        "required_concept_retention"
    ]

    add_check(
        "minimum_concept_retention",
        retention,
        required_retention,
        retention >= required_retention,
    )

    integrity_checks = {
        "missing_ids": "maximum_missing_concepts",
        "unknown_ids": "maximum_unknown_concepts",
        "duplicate_concepts":
            "maximum_duplicate_concepts",
        "modified_concept_records":
            "maximum_modified_records",
    }

    for field, criterion in integrity_checks.items():

        values = [
            record["integrity"][field]
            for record in records
        ]

        observed = max(
            len(value)
            if isinstance(value, list)
            else value
            for value in values
        )

        required = criteria[criterion]

        add_check(
            criterion,
            observed,
            required,
            observed <= required,
        )

    thresholds = criteria[
        "minimum_candidate_mean_f1_by_noise_level"
    ]

    for level in NOISE_LEVELS:

        observed = noise_analysis[level][
            CANDIDATE
        ]["mean_f1"]

        required = thresholds[level]

        add_check(
            f"candidate_mean_f1_{level}",
            observed,
            required,
            observed >= required,
        )

    maximum_degradation = max(
        0.0,
        *[
            -noise_analysis[level][
                "candidate_difference_pp"
            ]
            for level in NOISE_LEVELS
        ],
    )

    permitted_degradation = criteria[
        "maximum_candidate_degradation_pp_by_noise_level"
    ]

    add_check(
        "maximum_candidate_degradation_pp",
        maximum_degradation,
        permitted_degradation,
        maximum_degradation <= permitted_degradation,
    )

    return {
        "checks": checks,
        "checks_passed": sum(
            check["passed"] for check in checks
        ),
        "total_checks": len(checks),
        "aggregate_acceptance_passed": all(
            check["passed"] for check in checks
        ),
    }


def build_report(manifest, execution, records):

    overall = compare_configurations(records)

    noise_analysis = build_noise_analysis(records)

    subject_analysis = build_subject_analysis(records)

    subject_noise_analysis = (
        build_subject_noise_analysis(records)
    )

    paired = build_paired_comparison(records)

    errors = analyse_errors(records)

    acceptance = evaluate_acceptance(
        manifest,
        records,
        noise_analysis,
    )

    assert math.isclose(
        paired["mean_difference_pp"],
        overall["candidate_difference_pp"],
        abs_tol=1e-9,
    )

    assert len(errors) == (
        len(records)
        - sum(
            overall[configuration][
                "exact_partition_matches"
            ]
            for configuration in CONFIGURATIONS
        )
    )

    return {
        "experiment_type":
            "explanation_noise_robustness_evaluation",

        "model": manifest["model"],

        "frozen_manifest_sha256":
            EXPECTED_MANIFEST_SHA256,

        "execution_manifest_sha256":
            hash_file(EXECUTION_PATH),

        "frozen_at": manifest["frozen_at"],

        "completed_at": execution["completed_at"],

        "successful_experiments": len(records),

        "failed_attempts": execution["failed_attempts"],

        "interrupted_attempts":
            execution["interrupted_attempts"],

        "unique_source_concepts":
            manifest["totals"]["unique_source_concepts"],

        "concept_instances":
            execution["concept_instances"],

        "evaluated_pairs":
            execution["evaluated_pairs"],

        "configurations": {
            configuration: overall[configuration]
            for configuration in CONFIGURATIONS
        },

        "candidate_difference_pp":
            overall["candidate_difference_pp"],

        "noise_level_results": noise_analysis,

        "subject_results": subject_analysis,

        "subject_noise_results":
            subject_noise_analysis,

        "paired_comparison": paired,

        "nonperfect_experiments": errors,

        "acceptance_criteria":
            manifest["acceptance_criteria"],

        "acceptance": acceptance,

        "experiment_records": [
            {
                key: value
                for key, value in record.items()
                if key not in (
                    "reference",
                    "prediction",
                )
            }
            for record in records
        ],

        "limitations": manifest["limitations"] + [
            "Noise robustness does not establish "
            "end-to-end transcription robustness.",

            "Differences between configurations "
            "are descriptive, not evidence of "
            "statistical significance.",

            "V1 and V3 differ in prompt instructions "
            "as well as timestamp visibility.",

            "Perfect partition agreement does not "
            "validate explanation accuracy or "
            "section-title quality.",
        ],

        "production_configuration_selected": False,
    }


def markdown_cell(value):

    return str(value).replace(
        "|", "\\|"
    ).replace("\n", " ")


def generate_markdown(report):

    lines = [
        "# Explanation Noise Robustness Evaluation",
        "",
        "## Experimental design",
        "",
        "This evaluation compares the original "
        "topic-grouping configuration (V1) with "
        "the semantic-first, timestamp-hidden "
        "configuration (V3).",
        "",
        f"- Model: `{report['model']}`",
        f"- Successful experiments: "
        f"{report['successful_experiments']}",
        f"- Failed attempts: "
        f"{report['failed_attempts']}",
        f"- Interrupted attempts: "
        f"{report['interrupted_attempts']}",
        f"- Distinct source concepts: "
        f"{report['unique_source_concepts']}",
        f"- Concept instances: "
        f"{report['concept_instances']}",
        f"- Pairwise decisions: "
        f"{report['evaluated_pairs']}",
        "",
        "## Overall performance",
        "",
        "| Metric | V1 | V3 |",
        "|---|---:|---:|",
    ]

    v1 = report["configurations"][BASELINE]

    v3 = report["configurations"][CANDIDATE]

    metric_labels = {
        "mean_f1": "Mean pairwise F1",
        "micro_f1": "Micro F1",
        "micro_precision": "Micro precision",
        "micro_recall": "Micro recall",
        "pooled_rand_index": "Pooled Rand index",
        "minimum_f1": "Minimum F1",
        "exact_partition_rate": "Exact partition rate",
        "mean_concept_retention": "Concept retention",
    }

    for key, label in metric_labels.items():

        lines.append(
            f"| {label} | "
            f"{percentage(v1[key])} | "
            f"{percentage(v3[key])} |"
        )

    lines.extend([
        f"| Exact partitions | "
        f"{v1['exact_partition_matches']}/30 | "
        f"{v3['exact_partition_matches']}/30 |",

        f"| False-positive pairs | "
        f"{v1['false_positive']} | "
        f"{v3['false_positive']} |",

        f"| False-negative pairs | "
        f"{v1['false_negative']} | "
        f"{v3['false_negative']} |",

        f"| Mean latency | "
        f"{v1['mean_latency_seconds']:.3f}s | "
        f"{v3['mean_latency_seconds']:.3f}s |",

        "",
        f"Mean F1 difference: "
        f"**{report['candidate_difference_pp']:+.2f} pp**.",
        "",
        "## Performance by noise severity",
        "",
        "| Noise | V1 mean F1 | V3 mean F1 | "
        "V3 - V1 (pp) | V3 degradation from clean (pp) |",
        "|---|---:|---:|---:|---:|",
    ])

    for level in NOISE_LEVELS:

        comparison = report["noise_level_results"][level]

        baseline = comparison[BASELINE]

        candidate = comparison[CANDIDATE]

        lines.append(
            f"| {level.title()} | "
            f"{percentage(baseline['mean_f1'])} | "
            f"{percentage(candidate['mean_f1'])} | "
            f"{comparison['candidate_difference_pp']:+.2f} | "
            f"{candidate['degradation_from_clean_pp']:.2f} |"
        )

    lines.extend([
        "",
        "## Performance by subject",
        "",
        "| Subject | V1 mean F1 | V3 mean F1 | "
        "Difference (pp) |",
        "|---|---:|---:|---:|",
    ])

    for subject, comparison in (
        report["subject_results"].items()
    ):

        lines.append(
            f"| {markdown_cell(subject)} | "
            f"{percentage(comparison[BASELINE]['mean_f1'])} | "
            f"{percentage(comparison[CANDIDATE]['mean_f1'])} | "
            f"{comparison['candidate_difference_pp']:+.2f} |"
        )

    lines.extend([
        "",
        "## Subject-level noise sensitivity",
        "",
        "| Subject | Noise | V1 F1 | V3 F1 |",
        "|---|---|---:|---:|",
    ])

    for subject, levels in (
        report["subject_noise_results"].items()
    ):

        for level, comparison in levels.items():

            lines.append(
                f"| {markdown_cell(subject)} | "
                f"{level.title()} | "
                f"{percentage(comparison[BASELINE]['mean_f1'])} | "
                f"{percentage(comparison[CANDIDATE]['mean_f1'])} |"
            )

    paired = report["paired_comparison"]

    lines.extend([
        "",
        "## Paired configuration comparison",
        "",
        f"- Candidate wins: {paired['candidate_wins']}",
        f"- Baseline wins: {paired['baseline_wins']}",
        f"- Ties: {paired['ties']}",
        "",
        "## Error analysis",
        "",
    ])

    for error in report["nonperfect_experiments"]:

        lines.extend([
            f"### {error['subject']} — "
            f"{error['noise_level']} — "
            f"seed {error['seed']}",
            "",
            f"Configuration: `{error['configuration']}`",
            "",
            f"Pairwise F1: "
            f"{percentage(error['pairwise_f1'])}",
            "",
            "**Reference sections**",
            "",
        ])

        for section in error["reference_sections"]:

            lines.append(
                f"- {section['title']}: "
                + "; ".join(section["concepts"])
            )

        lines.extend([
            "",
            "**Predicted sections**",
            "",
        ])

        for section in error["predicted_sections"]:

            lines.append(
                f"- {section['title']}: "
                + "; ".join(section["concepts"])
            )

        lines.extend([
            "",
            f"Incorrectly grouped pairs: "
            f"{len(error['false_positive_pairs'])}",

            f"Incorrectly separated pairs: "
            f"{len(error['false_negative_pairs'])}",
            "",
        ])

    lines.extend([
        "## Frozen acceptance criteria",
        "",
        "| Criterion | Observed | Required | Status |",
        "|---|---:|---:|---|",
    ])

    for check in report["acceptance"]["checks"]:

        name = check["criterion"]

        observed = check["observed"]

        required = check["required"]

        if "f1" in name or "retention" in name:

            observed = percentage(observed)

            required = percentage(required)

        elif name.endswith("_pp"):

            observed = f"{observed:.2f} pp"

            required = f"{required:.2f} pp"

        status = "PASS" if check["passed"] else "FAIL"

        lines.append(
            f"| {name} | {observed} | "
            f"{required} | {status} |"
        )

    accepted = report["acceptance"][
        "aggregate_acceptance_passed"
    ]

    lines.extend([
        "",
        "**Aggregate acceptance: "
        + ("PASS" if accepted else "FAIL")
        + "**",
        "",
        "Production configuration selected: **No**.",
        "",
        "## Limitations",
        "",
    ])

    for limitation in report["limitations"]:

        lines.append(f"- {limitation}")

    lines.extend([
        "",
        "## Reproducibility",
        "",
        "Frozen manifest SHA-256:",
        "",
        f"`{report['frozen_manifest_sha256']}`",
        "",
        "Execution manifest SHA-256:",
        "",
        f"`{report['execution_manifest_sha256']}`",
        "",
    ])

    return "\n".join(lines)


def print_summary(report):

    print("\nOVERALL CONFIGURATION RESULTS")
    print("=" * 60)

    for configuration, metrics in (
        report["configurations"].items()
    ):

        print(f"\n{configuration}")

        print(
            "Mean F1:",
            percentage(metrics["mean_f1"]),
        )

        print(
            "Micro F1:",
            percentage(metrics["micro_f1"]),
        )

        print(
            "Micro precision:",
            percentage(metrics["micro_precision"]),
        )

        print(
            "Micro recall:",
            percentage(metrics["micro_recall"]),
        )

        print(
            "Exact partitions:",
            f"{metrics['exact_partition_matches']}/"
            f"{metrics['experiments']}",
        )

        print(
            "False-positive pairs:",
            metrics["false_positive"],
        )

        print(
            "False-negative pairs:",
            metrics["false_negative"],
        )

        print(
            "Mean latency:",
            f"{metrics['mean_latency_seconds']:.3f}s",
        )

    print("\nNOISE SENSITIVITY")
    print("=" * 60)

    for level, comparison in (
        report["noise_level_results"].items()
    ):

        print(
            f"{level:10s} | "
            f"V1: {comparison[BASELINE]['mean_f1']:.2%} | "
            f"V3: {comparison[CANDIDATE]['mean_f1']:.2%} | "
            f"Difference: "
            f"{comparison['candidate_difference_pp']:+.2f} pp"
        )

    print("\nPAIRED COMPARISON")
    print("=" * 60)

    paired = report["paired_comparison"]

    print("Candidate wins:", paired["candidate_wins"])

    print("Baseline wins:", paired["baseline_wins"])

    print("Ties:", paired["ties"])

    print("\nNON-PERFECT EXPERIMENTS")
    print("=" * 60)

    for error in report["nonperfect_experiments"]:

        print(
            f"{error['experiment_key']} | "
            f"F1: {error['pairwise_f1']:.2%} | "
            f"FP: {len(error['false_positive_pairs'])} | "
            f"FN: {len(error['false_negative_pairs'])}"
        )

    print("\nFROZEN ACCEPTANCE CHECKS")
    print("=" * 60)

    for check in report["acceptance"]["checks"]:

        status = "PASS" if check["passed"] else "FAIL"

        print(
            f"[{status}] {check['criterion']} | "
            f"Observed: {check['observed']} | "
            f"Required: {check['required']}"
        )


def main():

    if not __debug__:

        raise RuntimeError(
            "Run without Python optimisation."
        )

    print("NOISE ROBUSTNESS REPORT GENERATOR")
    print("=" * 60)

    manifest, execution, records = (
        load_validated_records()
    )

    report = build_report(
        manifest,
        execution,
        records,
    )

    markdown = generate_markdown(report)

    verify_frozen_files(manifest)

    assert hash_file(EXECUTION_PATH) == (
        report["execution_manifest_sha256"]
    )

    save_json(REPORT_PATH, report)

    MARKDOWN_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = MARKDOWN_PATH.with_suffix(
        ".md.tmp"
    )

    temporary_path.write_text(
        markdown,
        encoding="utf-8",
    )

    temporary_path.replace(MARKDOWN_PATH)

    assert load_json(REPORT_PATH) == report

    print_summary(report)

    acceptance = report["acceptance"]

    print("\nFINAL REPORT VALIDATION")
    print("=" * 60)

    print(
        "Successful experiments:",
        report["successful_experiments"],
    )

    print(
        "Concept instances:",
        report["concept_instances"],
    )

    print(
        "Evaluated pairs:",
        report["evaluated_pairs"],
    )

    print(
        "Non-perfect experiments:",
        len(report["nonperfect_experiments"]),
    )

    print(
        "Acceptance checks:",
        f"{acceptance['checks_passed']}/"
        f"{acceptance['total_checks']}",
    )

    print(
        "Aggregate acceptance passed:",
        acceptance["aggregate_acceptance_passed"],
    )

    print("Frozen fingerprints: PASS")

    print("Original experiment records modified: 0")

    print("API requests: 0")

    print("Production configuration selected: False")

    print("\nJSON report:")
    print(REPORT_PATH)

    print("\nMarkdown report:")
    print(MARKDOWN_PATH)

    print("\nNoise robustness report generated.")


if __name__ == "__main__":

    main()
