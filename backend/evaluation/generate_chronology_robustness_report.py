
import json
import hashlib
import math

from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent

RESULTS_DIR = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "prompt_comparison"
)

JSON_OUTPUT = (
    RESULTS_DIR
    / "chronology_robustness_report.json"
)

MARKDOWN_OUTPUT = (
    PROJECT_DIR
    / "docs"
    / "chronology_robustness_evaluation.md"
)

BASELINE = "v1_baseline"
SEMANTIC = "v2_semantic_first"
CANDIDATE = "v3_timestamp_hidden"

SUITES = {
    "chronology_comparison": {
        "title": "Controlled chronology comparison",
        "filename": "consolidated_prompt_comparison.json",
        "configurations": (
            BASELINE,
            SEMANTIC,
            CANDIDATE,
        ),
        "acceptance_field": None,
    },

    "synthetic_regression": {
        "title": "Original synthetic regression",
        "filename": "original_benchmark_regression_report.json",
        "configurations": (
            BASELINE,
            CANDIDATE,
        ),
        "acceptance_field":
            "aggregate_acceptance_passed",
    },

    "real_lecture_regression": {
        "title": "Real lecture regression",
        "filename": "real_lecture_regression_report.json",
        "configurations": (
            BASELINE,
            CANDIDATE,
        ),
        "acceptance_field": "acceptance_passed",
    },

    "held_out_evaluation": {
        "title": "Held-out academic evaluation",
        "filename": "held_out_evaluation_report.json",
        "configurations": (
            BASELINE,
            CANDIDATE,
        ),
        "acceptance_field":
            "held_out_acceptance_passed",
    },
}


def load_json(path):

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def hash_file(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def atomic_write(path, content):

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = path.with_suffix(".tmp")

    temporary_path.write_text(
        content,
        encoding="utf-8",
    )

    temporary_path.replace(path)


def safe_divide(numerator, denominator):

    if denominator == 0:
        return None

    return numerator / denominator


def assert_close(actual, expected):

    assert math.isclose(
        actual,
        expected,
        rel_tol=1e-9,
        abs_tol=1e-9,
    ), f"Metric mismatch: {actual} != {expected}"


def validate_metrics(metrics):

    tp = metrics["true_positive"]
    fp = metrics["false_positive"]
    fn = metrics["false_negative"]
    tn = metrics["true_negative"]

    assert all(
        isinstance(value, int) and value >= 0
        for value in (tp, fp, fn, tn)
    )

    assert tp + fp + fn + tn == (
        metrics["total_pairs"]
    )

    precision = safe_divide(tp, tp + fp)

    recall = safe_divide(tp, tp + fn)

    f1 = safe_divide(
        2 * tp,
        2 * tp + fp + fn,
    )

    rand_index = safe_divide(
        tp + tn,
        metrics["total_pairs"],
    )

    assert_close(
        metrics["micro_precision"],
        precision,
    )

    assert_close(
        metrics["micro_recall"],
        recall,
    )

    assert_close(
        metrics["micro_f1"],
        f1,
    )

    assert_close(
        metrics["pooled_rand_index"],
        rand_index,
    )

    assert_close(
        metrics["exact_partition_rate"],
        metrics["exact_partition_matches"]
        / metrics["experiments"],
    )

    assert 0 <= metrics["minimum_f1"] <= (
        metrics["mean_f1"]
    ) <= metrics["maximum_f1"] <= 1

    assert 0 <= (
        metrics["mean_concept_retention"]
    ) <= 1

    assert metrics["mean_latency_seconds"] >= 0

    return True


def extract_metrics(data, configuration):

    content = data["configurations"][
        configuration
    ]

    # Chronology comparison uses nested metrics.
    # The regression reports use direct metrics.

    metrics = content.get(
        "metrics",
        content,
    )

    validate_metrics(metrics)

    return metrics


def load_suite(suite_key, specification):

    path = RESULTS_DIR / specification["filename"]

    if not path.is_file():

        raise FileNotFoundError(path)

    data = load_json(path)

    assert data[
        "production_configuration_selected"
    ] is False

    expected_configurations = set(
        specification["configurations"]
    )

    assert set(data["configurations"]) == (
        expected_configurations
    )

    configurations = {}

    for configuration in specification[
        "configurations"
    ]:

        metrics = extract_metrics(
            data,
            configuration,
        )

        configurations[configuration] = metrics

        print(
            f"[PASS] {configuration} | "
            f"F1: {metrics['mean_f1']:.2%}"
        )

    experiments = sum(
        metrics["experiments"]
        for metrics in configurations.values()
    )

    concept_instances = sum(
        metrics["concept_instances"]
        for metrics in configurations.values()
    )

    evaluated_pairs = sum(
        metrics["total_pairs"]
        for metrics in configurations.values()
    )

    assert experiments == (
        data["successful_experiments"]
    )

    if "concept_instances" in data:

        assert concept_instances == (
            data["concept_instances"]
        )

    if "evaluated_pairs" in data:

        assert evaluated_pairs == (
            data["evaluated_pairs"]
        )

    baseline = configurations[BASELINE]
    candidate = configurations[CANDIDATE]

    assert baseline["experiments"] == (
        candidate["experiments"]
    )

    assert baseline["concept_instances"] == (
        candidate["concept_instances"]
    )

    assert baseline["total_pairs"] == (
        candidate["total_pairs"]
    )

    assert (
        baseline["true_positive"]
        + baseline["false_negative"]
    ) == (
        candidate["true_positive"]
        + candidate["false_negative"]
    )

    acceptance_field = specification[
        "acceptance_field"
    ]

    acceptance = None

    if acceptance_field is not None:

        checks = data["acceptance_checks"]

        acceptance = {
            "passed": data[acceptance_field],
            "checks": checks,
            "passed_checks": sum(checks.values()),
            "total_checks": len(checks),
        }

        assert acceptance["passed"] == all(
            checks.values()
        )

    difference_pp = (
        candidate["mean_f1"]
        - baseline["mean_f1"]
    ) * 100

    if "mean_f1_difference_pp" in data:

        assert_close(
            difference_pp,
            data["mean_f1_difference_pp"],
        )

    if "f1_difference_pp" in data:

        assert_close(
            difference_pp,
            data["f1_difference_pp"],
        )

    print("[PASS] Pairwise metric consistency")
    print("[PASS] Experiment accounting")

    return {
        "suite_key": suite_key,
        "title": specification["title"],
        "source_report": str(
            path.relative_to(BACKEND_DIR)
        ),
        "source_sha256": hash_file(path),
        "model": data.get("model"),
        "successful_experiments": experiments,
        "concept_instances": concept_instances,
        "evaluated_pairs": evaluated_pairs,
        "configurations": configurations,
        "candidate_difference_pp": difference_pp,
        "acceptance": acceptance,
        "subject_results": data.get(
            "subject_results",
            [],
        ),
        "limitations": data.get(
            "limitations",
            [],
        ),
        "recorded_logical_attempts": data.get(
            "logical_attempts"
        ),
        "recorded_failed_attempts": data.get(
            "failed_attempts",
            data.get("historical_failed_attempts"),
        ),
    }


def build_chronology_analysis(suite):

    configurations = suite["configurations"]

    baseline = configurations[BASELINE]
    semantic = configurations[SEMANTIC]
    candidate = configurations[CANDIDATE]

    return {
        "baseline_mean_f1":
            baseline["mean_f1"],

        "semantic_first_mean_f1":
            semantic["mean_f1"],

        "candidate_mean_f1":
            candidate["mean_f1"],

        "semantic_first_improvement_pp": (
            semantic["mean_f1"]
            - baseline["mean_f1"]
        ) * 100,

        "timestamp_removal_improvement_pp": (
            candidate["mean_f1"]
            - semantic["mean_f1"]
        ) * 100,

        "total_improvement_pp": (
            candidate["mean_f1"]
            - baseline["mean_f1"]
        ) * 100,

        "baseline_false_positives":
            baseline["false_positive"],

        "candidate_false_positives":
            candidate["false_positive"],

        "false_positive_reduction": (
            1
            - candidate["false_positive"]
            / baseline["false_positive"]
        ),

        "baseline_false_negatives":
            baseline["false_negative"],

        "candidate_false_negatives":
            candidate["false_negative"],

        "false_negative_reduction": (
            1
            - candidate["false_negative"]
            / baseline["false_negative"]
        ),

        "baseline_exact_partitions":
            baseline["exact_partition_matches"],

        "candidate_exact_partitions":
            candidate["exact_partition_matches"],

        "variants_per_configuration":
            baseline["experiments"],
    }


def build_report(suites):

    chronology = suites[
        "chronology_comparison"
    ]

    analysis = build_chronology_analysis(
        chronology
    )

    total_experiments = sum(
        suite["successful_experiments"]
        for suite in suites.values()
    )

    total_concept_instances = sum(
        suite["concept_instances"]
        for suite in suites.values()
    )

    total_pairs = sum(
        suite["evaluated_pairs"]
        for suite in suites.values()
    )

    assert total_experiments == 41
    assert total_concept_instances == 406
    assert total_pairs == 1839

    all_retention_values = [
        metrics["mean_concept_retention"]
        for suite in suites.values()
        for metrics in suite["configurations"].values()
    ]

    minimum_reported_mean_retention = min(
        all_retention_values
    )

    regression_checks = {
        key: suite["acceptance"]["passed"]
        for key, suite in suites.items()
        if suite["acceptance"] is not None
    }

    decision_checks = {
        "chronology_improvement":
            analysis["total_improvement_pp"] > 0,

        "semantic_candidate_improvement":
            analysis[
                "timestamp_removal_improvement_pp"
            ] > 0,

        "reported_mean_concept_retention":
            minimum_reported_mean_retention == 1.0,

        "synthetic_regression":
            regression_checks["synthetic_regression"],

        "real_lecture_regression":
            regression_checks["real_lecture_regression"],

        "held_out_acceptance":
            regression_checks["held_out_evaluation"],
    }

    eligible = all(
        decision_checks.values()
    )

    models = sorted({
        suite["model"]
        for suite in suites.values()
        if suite["model"] is not None
    })

    assert len(models) == 1

    return {
        "experiment_type":
            "consolidated_chronology_robustness",

        "reported_model": models[0],

        "suite_count": len(suites),

        "successful_comparison_experiments":
            total_experiments,

        "concept_instances":
            total_concept_instances,

        "evaluated_pairs":
            total_pairs,

        "minimum_reported_mean_retention":
            minimum_reported_mean_retention,

        "suites": suites,

        "chronology_analysis": analysis,

        "decision_checks": decision_checks,

        "leading_candidate":
            CANDIDATE if eligible else None,

        "candidate_eligible_for_further_testing":
            eligible,

        "production_configuration_selected":
            False,

        "next_phase":
            "noisy_input_robustness",

        "limitations": [
            "Chronology variants reuse original concepts.",
            "Timestamp permutation changes chronological "
            "order and concept ID assignment together.",
            "V3 hides explicit timestamps but retains "
            "chronological input order and sequential IDs.",
            "Observed improvements do not establish "
            "a universal causal effect.",
            "Synthetic reference partitions are manually "
            "authored and not independently reviewed.",
            "The real lecture reference is a keyword "
            "baseline rather than expert ground truth.",
            "The real lecture evaluation uses previously "
            "extracted concepts, not raw transcripts.",
            "Held-out evaluation contains only three "
            "synthetic academic datasets.",
            "Alternative academically valid groupings "
            "may be penalised by the reference metrics.",
            "Section title quality is not evaluated.",
            "Pairwise decisions and repeated concept "
            "instances are not independent observations.",
            "The experiment count excludes earlier "
            "exploratory and reproducibility experiments.",
            "Successful logical experiments are not "
            "equivalent to individual API attempts.",
            "API attempt accounting is incomplete "
            "across the four source reports.",
            "No production deployment decision has "
            "been made.",
        ],
    }


def build_markdown(report):

    analysis = report["chronology_analysis"]

    lines = [
        "# Chronology Robustness Evaluation",
        "",
        "## Executive Summary",
        "",
        f"- Reported model: `{report['reported_model']}`",
        f"- Evaluation suites: {report['suite_count']}",
        f"- Successful comparison experiments: "
        f"{report['successful_comparison_experiments']}",
        f"- Concept instances: {report['concept_instances']}",
        f"- Pairwise decisions: {report['evaluated_pairs']}",
        f"- Minimum reported mean retention: "
        f"{report['minimum_reported_mean_retention']:.2%}",
        "",
        "## Experimental Configurations",
        "",
        "| Configuration | Instructions | Explicit timestamps |",
        "|---|---|---|",
        "| V1 | Original | Visible |",
        "| V2 | Semantic-first | Visible |",
        "| V3 | Semantic-first | Hidden |",
        "",
        "All configurations preserve original concept "
        "records through deterministic reconstruction.",
        "",
        "## Evaluation Results",
        "",
        "| Evaluation suite | V1 mean F1 | "
        "V3 mean F1 | Difference |",
        "|---|---:|---:|---:|",
    ]

    for suite in report["suites"].values():

        baseline = suite["configurations"][BASELINE]
        candidate = suite["configurations"][CANDIDATE]

        lines.append(
            f"| {suite['title']} | "
            f"{baseline['mean_f1']:.2%} | "
            f"{candidate['mean_f1']:.2%} | "
            f"{suite['candidate_difference_pp']:+.2f} pp |"
        )

    lines.extend([
        "",
        "## Controlled Chronology Comparison",
        "",
        "| Metric | V1 | V2 | V3 |",
        "|---|---:|---:|---:|",
    ])

    chronology = report["suites"][
        "chronology_comparison"
    ]["configurations"]

    for label, key in (
        ("Mean F1", "mean_f1"),
        ("Micro precision", "micro_precision"),
        ("Micro recall", "micro_recall"),
        ("Micro F1", "micro_f1"),
        ("Pooled Rand index", "pooled_rand_index"),
        ("Minimum F1", "minimum_f1"),
        ("Exact partition rate", "exact_partition_rate"),
    ):

        values = [
            f"{chronology[configuration][key]:.2%}"
            for configuration in (
                BASELINE,
                SEMANTIC,
                CANDIDATE,
            )
        ]

        lines.append(
            f"| {label} | "
            + " | ".join(values)
            + " |"
        )

    lines.extend([
        "",
        "### Observed Improvements",
        "",
        f"- V1 to V2: "
        f"{analysis['semantic_first_improvement_pp']:+.2f} pp.",
        f"- V2 to V3: "
        f"{analysis['timestamp_removal_improvement_pp']:+.2f} pp.",
        f"- V1 to V3: "
        f"{analysis['total_improvement_pp']:+.2f} pp.",
        f"- False-positive reduction: "
        f"{analysis['false_positive_reduction']:.2%}.",
        f"- False-negative reduction: "
        f"{analysis['false_negative_reduction']:.2%}.",
        "",
        "These results are descriptive comparisons "
        "on the evaluated development variants.",
        "",
        "## Regression and Held-Out Results",
        "",
    ])

    for suite in report["suites"].values():

        if suite["acceptance"] is None:
            continue

        acceptance = suite["acceptance"]

        outcome = (
            "PASS" if acceptance["passed"] else "FAIL"
        )

        lines.extend([
            f"### {suite['title']}",
            "",
            f"Acceptance: **{outcome}**",
            "",
            f"Checks passed: "
            f"{acceptance['passed_checks']}/"
            f"{acceptance['total_checks']}",
            "",
        ])

        if suite["subject_results"]:

            lines.extend([
                "| Subject | V1 F1 | V3 F1 | Difference |",
                "|---|---:|---:|---:|",
            ])

            for subject in suite["subject_results"]:

                lines.append(
                    f"| {subject['subject']} | "
                    f"{subject['baseline_f1']:.2%} | "
                    f"{subject['candidate_f1']:.2%} | "
                    f"{subject['difference_pp']:+.2f} pp |"
                )

            lines.append("")

            for subject in suite["subject_results"]:

                disagreement = subject.get(
                    "candidate_disagreements",
                    {},
                )

                if not disagreement:
                    continue

                if disagreement["classification"] == (
                    "exact_partition"
                ):
                    continue

                lines.extend([
                    f"**{subject['subject']} disagreement:** "
                    f"{disagreement['classification']}",
                    "",
                ])

                for pair_type in (
                    "false_positive_pairs",
                    "false_negative_pairs",
                ):

                    for pair in disagreement[pair_type]:

                        names = " / ".join(
                            pair["concept_names"]
                        )

                        lines.append(
                            f"- {pair_type}: {names}"
                        )

                lines.append("")

    lines.extend([
        "## Experimental Accounting",
        "",
        "| Suite | Experiments | Concept instances | Pairs |",
        "|---|---:|---:|---:|",
    ])

    for suite in report["suites"].values():

        lines.append(
            f"| {suite['title']} | "
            f"{suite['successful_experiments']} | "
            f"{suite['concept_instances']} | "
            f"{suite['evaluated_pairs']} |"
        )

    lines.extend([
        f"| **Total** | "
        f"**{report['successful_comparison_experiments']}** | "
        f"**{report['concept_instances']}** | "
        f"**{report['evaluated_pairs']}** |",
        "",
        "## Engineering Decision",
        "",
    ])

    for name, passed in report["decision_checks"].items():

        status = "PASS" if passed else "FAIL"

        lines.append(
            f"- {name}: **{status}**"
        )

    lines.extend([
        "",
        f"Leading candidate: `{report['leading_candidate']}`",
        "",
        "The candidate remains experimental. "
        "Production integration is pending further "
        "robustness evaluation.",
        "",
        "## Limitations",
        "",
    ])

    for limitation in report["limitations"]:

        lines.append(f"- {limitation}")

    lines.extend([
        "",
        "## Source Report Fingerprints",
        "",
    ])

    for suite in report["suites"].values():

        lines.extend([
            f"### {suite['title']}",
            "",
            f"- Source: `{suite['source_report']}`",
            f"- SHA-256: `{suite['source_sha256']}`",
            "",
        ])

    return "\n".join(lines)


def main():

    print("CONSOLIDATED CHRONOLOGY ROBUSTNESS REPORT")
    print("=" * 60)

    suites = {}

    for suite_key, specification in SUITES.items():

        print(f"\n{specification['title']}")
        print("-" * 60)

        suites[suite_key] = load_suite(
            suite_key,
            specification,
        )

    report = build_report(suites)

    atomic_write(
        JSON_OUTPUT,
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ),
    )

    atomic_write(
        MARKDOWN_OUTPUT,
        build_markdown(report),
    )

    assert load_json(JSON_OUTPUT) == report

    # Confirm that none of the source reports changed.

    for suite in suites.values():

        path = BACKEND_DIR / suite["source_report"]

        assert hash_file(path) == (
            suite["source_sha256"]
        )

    print("\nCONSOLIDATED RESULTS")
    print("=" * 60)

    for suite in suites.values():

        baseline = suite["configurations"][BASELINE]
        candidate = suite["configurations"][CANDIDATE]

        print(
            f"{suite['title']} | "
            f"V1: {baseline['mean_f1']:.2%} | "
            f"V3: {candidate['mean_f1']:.2%} | "
            f"Difference: "
            f"{suite['candidate_difference_pp']:+.2f} pp"
        )

    print("\nCHRONOLOGY IMPROVEMENTS")
    print("=" * 60)

    analysis = report["chronology_analysis"]

    print(
        "Semantic-first improvement:",
        f"{analysis['semantic_first_improvement_pp']:+.2f} pp",
    )

    print(
        "Timestamp removal improvement:",
        f"{analysis['timestamp_removal_improvement_pp']:+.2f} pp",
    )

    print(
        "Total improvement:",
        f"{analysis['total_improvement_pp']:+.2f} pp",
    )

    print(
        "False-positive reduction:",
        f"{analysis['false_positive_reduction']:.2%}",
    )

    print(
        "False-negative reduction:",
        f"{analysis['false_negative_reduction']:.2%}",
    )

    print("\nENGINEERING DECISION CHECKS")
    print("=" * 60)

    for name, passed in report["decision_checks"].items():

        status = "PASS" if passed else "FAIL"

        print(f"[{status}] {name}")

    print("\nFINAL VALIDATION")
    print("=" * 60)

    print("Validated reports:", report["suite_count"])

    print(
        "Successful comparison experiments:",
        report["successful_comparison_experiments"],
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
        "Leading candidate:",
        report["leading_candidate"],
    )

    print(
        "Eligible for further testing:",
        report["candidate_eligible_for_further_testing"],
    )

    print("Production configuration selected: False")
    print("Source reports modified: 0")
    print("API requests: 0")

    print("\nJSON report:")
    print(JSON_OUTPUT)

    print("\nMarkdown report:")
    print(MARKDOWN_OUTPUT)

    print("\nChronology robustness report generated.")


if __name__ == "__main__":
    main()
