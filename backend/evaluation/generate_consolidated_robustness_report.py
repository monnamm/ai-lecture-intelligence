
import hashlib
import json
import math
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent

OUTPUT_DIR = BACKEND_DIR / "data" / "evaluation_results"

JSON_OUTPUT = OUTPUT_DIR / "consolidated_robustness_report.json"

MARKDOWN_OUTPUT = (
    PROJECT_DIR
    / "docs"
    / "consolidated_robustness_evaluation.md"
)

BASELINE = "v1_baseline"
CANDIDATE = "v3_timestamp_hidden"

EXPECTED_MODEL = "gemini-3.5-flash-lite"

SOURCE_REPORTS = {
    "chronology": {
        "path": (
            OUTPUT_DIR
            / "prompt_comparison"
            / "chronology_robustness_report.json"
        ),
        "sha256": (
            "87bd9f023e418cd1eb4b97f8f581c1b09"
            "cb9ec9f8f81b266f494d9e6f42f8e2b"
        ),
    },
    "noise": {
        "path": (
            OUTPUT_DIR
            / "noise_robustness"
            / "noise_robustness_report.json"
        ),
        "sha256": (
            "23cc03ff8c5d8c104e0040716d28e71a7"
            "185be59b489aee63ee2f89845b9ac09"
        ),
    },
    "ambiguity": {
        "path": (
            OUTPUT_DIR
            / "ambiguity_robustness"
            / "ambiguity_robustness_report.json"
        ),
        "sha256": (
            "97fa4045819bd21728aa3c5ce995d27e1"
            "df4095fd5a75fc4306b434c0cfbcdbb"
        ),
    },
}

CHRONOLOGY_SUITE_KEYS = (
    "chronology_comparison",
    "synthetic_regression",
    "real_lecture_regression",
    "held_out_evaluation",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_text(path, content):
    path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path = path.with_suffix(
        path.suffix + ".tmp"
    )

    temporary_path.write_text(
        content,
        encoding="utf-8",
    )

    temporary_path.replace(path)


def save_json(path, data):
    save_text(
        path,
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
            allow_nan=False,
        ) + "\n",
    )


def close(first, second):
    return math.isclose(
        first,
        second,
        rel_tol=1e-9,
        abs_tol=1e-9,
    )


def percent(value):
    return f"{value * 100:.2f}%"


def percentage_points(value):
    return f"{value:+.2f} pp"


def load_source_reports():
    reports = {}
    provenance = {}

    for name, source in SOURCE_REPORTS.items():
        path = source["path"]

        require(
            path.is_file(),
            f"Missing source report: {path}",
        )

        raw = path.read_bytes()
        observed_hash = hashlib.sha256(raw).hexdigest()

        require(
            observed_hash == source["sha256"],
            f"Source fingerprint mismatch: {name}",
        )

        report = json.loads(raw)

        require(
            report["production_configuration_selected"] is False,
            f"Unexpected production decision: {name}",
        )

        model = report.get(
            "model",
            report.get("reported_model"),
        )

        require(
            model == EXPECTED_MODEL,
            f"Unexpected model in {name}: {model}",
        )

        reports[name] = report

        provenance[name] = {
            "path": str(path.relative_to(BACKEND_DIR)),
            "sha256": observed_hash,
            "model": model,
            "size_bytes": len(raw),
        }

        print(f"[PASS] Source report: {name}")

    return reports, provenance


def validate_pair_metrics(metrics):
    tp = metrics["true_positive"]
    fp = metrics["false_positive"]
    fn = metrics["false_negative"]
    tn = metrics["true_negative"]

    counts = (tp, fp, fn, tn)

    require(
        all(
            isinstance(value, int)
            and not isinstance(value, bool)
            and value >= 0
            for value in counts
        ),
        "Invalid pairwise confusion counts.",
    )

    require(
        sum(counts) == metrics["total_pairs"],
        "Pairwise confusion counts do not reconcile.",
    )

    denominator = 2 * tp + fp + fn

    require(
        denominator > 0,
        "Undefined aggregate pairwise F1.",
    )

    expected_f1 = 2 * tp / denominator

    require(
        close(expected_f1, metrics["micro_f1"]),
        "Reported micro F1 does not reconcile.",
    )


def validate_standard_configuration(metrics):
    validate_pair_metrics(metrics)

    for key in (
        "mean_f1",
        "micro_f1",
        "mean_concept_retention",
        "exact_partition_rate",
    ):
        require(
            0 <= metrics[key] <= 1,
            f"Invalid metric: {key}",
        )

    require(
        metrics["experiments"] > 0,
        "Configuration has no experiments.",
    )

    require(
        metrics["concept_instances"] > 0,
        "Configuration has no concept instances.",
    )

    require(
        close(
            metrics["exact_partition_rate"],
            metrics["exact_partition_matches"]
            / metrics["experiments"],
        ),
        "Exact partition rate does not reconcile.",
    )

    require(
        metrics["mean_latency_seconds"] >= 0,
        "Negative processing latency.",
    )


def validate_ambiguity_configuration(metrics):
    validate_pair_metrics(
        metrics["strict_pair_metrics"]
    )

    validate_pair_metrics(
        metrics["best_pair_metrics"]
    )

    require(
        0 <= metrics["mean_strict_f1"]
        <= metrics["mean_best_f1"] <= 1,
        "Invalid strict or best-reference F1.",
    )

    require(
        metrics["primary_exact_matches"]
        + metrics["alternative_exact_matches"]
        + metrics["no_exact_matches"]
        == metrics["experiments"],
        "Ambiguity outcomes do not reconcile.",
    )

    require(
        metrics["primary_exact_matches"]
        + metrics["alternative_exact_matches"]
        == metrics["any_exact_matches"],
        "Accepted exact matches do not reconcile.",
    )

    require(
        close(
            metrics["exact_match_rate"],
            metrics["any_exact_matches"]
            / metrics["experiments"],
        ),
        "Ambiguity exact-match rate does not reconcile.",
    )

    require(
        close(
            metrics["mean_ambiguity_adjustment_pp"],
            (
                metrics["mean_best_f1"]
                - metrics["mean_strict_f1"]
            ) * 100,
        ),
        "Ambiguity adjustment does not reconcile.",
    )

    require(
        metrics["strict_pair_metrics"]["total_pairs"]
        == metrics["best_pair_metrics"]["total_pairs"],
        "Strict and best-reference pair counts differ.",
    )

    require(
        0 <= metrics["mean_concept_retention"] <= 1,
        "Invalid ambiguity concept retention.",
    )


def build_standard_suite(
    key,
    title,
    configurations,
    successful_experiments,
    concept_instances,
    evaluated_pairs,
    acceptance,
    limitations,
):
    require(
        BASELINE in configurations
        and CANDIDATE in configurations,
        f"Missing comparison configurations: {key}",
    )

    for metrics in configurations.values():
        validate_standard_configuration(metrics)

    require(
        sum(
            item["experiments"]
            for item in configurations.values()
        ) == successful_experiments,
        f"Experiment count mismatch: {key}",
    )

    require(
        sum(
            item["concept_instances"]
            for item in configurations.values()
        ) == concept_instances,
        f"Concept instance mismatch: {key}",
    )

    require(
        sum(
            item["total_pairs"]
            for item in configurations.values()
        ) == evaluated_pairs,
        f"Pair count mismatch: {key}",
    )

    baseline = configurations[BASELINE]
    candidate = configurations[CANDIDATE]

    require(
        baseline["experiments"]
        == candidate["experiments"],
        f"Unequal comparison run counts: {key}",
    )

    require(
        baseline["concept_instances"]
        == candidate["concept_instances"]
        and baseline["total_pairs"]
        == candidate["total_pairs"],
        f"Unequal comparison coverage: {key}",
    )

    difference = (
        candidate["mean_f1"]
        - baseline["mean_f1"]
    ) * 100

    return {
        "suite_key": key,
        "title": title,
        "evaluation_method": "single_reference_pairwise",
        "successful_experiments": successful_experiments,
        "concept_instances": concept_instances,
        "evaluated_pairs": evaluated_pairs,
        "configurations": configurations,
        "baseline_mean_f1": baseline["mean_f1"],
        "candidate_mean_f1": candidate["mean_f1"],
        "candidate_difference_pp": difference,
        "acceptance": acceptance,
        "limitations": limitations,
    }


def build_chronology_suites(report):
    suites = {}

    require(
        set(report["suites"])
        == set(CHRONOLOGY_SUITE_KEYS),
        "Unexpected chronology suite structure.",
    )

    for key in CHRONOLOGY_SUITE_KEYS:
        source = report["suites"][key]

        source_path = (
            BACKEND_DIR / source["source_report"]
        )

        require(
            hash_file(source_path)
            == source["source_sha256"],
            f"Underlying chronology source changed: {key}",
        )

        suite = build_standard_suite(
            key=key,
            title=source["title"],
            configurations=source["configurations"],
            successful_experiments=source[
                "successful_experiments"
            ],
            concept_instances=source["concept_instances"],
            evaluated_pairs=source["evaluated_pairs"],
            acceptance=source["acceptance"],
            limitations=source["limitations"],
        )

        require(
            close(
                suite["candidate_difference_pp"],
                source["candidate_difference_pp"],
            ),
            f"Chronology difference mismatch: {key}",
        )

        suite["source_report"] = source["source_report"]
        suite["source_sha256"] = source["source_sha256"]

        suite["recorded_logical_attempts"] = source[
            "recorded_logical_attempts"
        ]

        suite["recorded_failed_attempts"] = source[
            "recorded_failed_attempts"
        ]

        suites[key] = suite

        print(f"[PASS] Chronology suite: {key}")

    totals = {
        "successful_experiments": sum(
            item["successful_experiments"]
            for item in suites.values()
        ),
        "concept_instances": sum(
            item["concept_instances"]
            for item in suites.values()
        ),
        "evaluated_pairs": sum(
            item["evaluated_pairs"]
            for item in suites.values()
        ),
    }

    require(
        totals["successful_experiments"]
        == report["successful_comparison_experiments"],
        "Chronology experiment total mismatch.",
    )

    for key in ("concept_instances", "evaluated_pairs"):
        require(
            totals[key] == report[key],
            f"Chronology total mismatch: {key}",
        )

    return suites


def build_noise_suite(report):
    suite = build_standard_suite(
        key="noise_robustness",
        title="Explanation noise robustness",
        configurations=report["configurations"],
        successful_experiments=report[
            "successful_experiments"
        ],
        concept_instances=report["concept_instances"],
        evaluated_pairs=report["evaluated_pairs"],
        acceptance=report["acceptance"],
        limitations=report["limitations"],
    )

    require(
        close(
            suite["candidate_difference_pp"],
            report["candidate_difference_pp"],
        ),
        "Noise improvement mismatch.",
    )

    require(
        len(report["experiment_records"])
        == report["successful_experiments"],
        "Noise experiment record count mismatch.",
    )

    suite["noise_level_results"] = report[
        "noise_level_results"
    ]

    suite["subject_results"] = report["subject_results"]
    suite["paired_comparison"] = report["paired_comparison"]

    suite["failed_attempts"] = report["failed_attempts"]
    suite["interrupted_attempts"] = report[
        "interrupted_attempts"
    ]

    suite["nonperfect_experiment_count"] = len(
        report["nonperfect_experiments"]
    )

    print("[PASS] Noise robustness suite")

    return suite


def build_ambiguity_suite(report):
    configurations = report["configurations"]

    require(
        set(configurations) == {BASELINE, CANDIDATE},
        "Unexpected ambiguity configurations.",
    )

    for metrics in configurations.values():
        validate_ambiguity_configuration(metrics)

    baseline = configurations[BASELINE]
    candidate = configurations[CANDIDATE]

    require(
        baseline["experiments"] == candidate["experiments"]
        and baseline["concept_instances"]
        == candidate["concept_instances"]
        and baseline["strict_pair_metrics"]["total_pairs"]
        == candidate["strict_pair_metrics"]["total_pairs"],
        "Unequal ambiguity comparison coverage.",
    )

    require(
        sum(
            item["experiments"]
            for item in configurations.values()
        ) == report["successful_experiments"],
        "Ambiguity experiment count mismatch.",
    )

    require(
        sum(
            item["concept_instances"]
            for item in configurations.values()
        ) == report["concept_instances"],
        "Ambiguity concept count mismatch.",
    )

    require(
        sum(
            item["strict_pair_metrics"]["total_pairs"]
            for item in configurations.values()
        ) == report["evaluated_pairs"],
        "Ambiguity pair count mismatch.",
    )

    require(
        report["reference_pair_comparisons"]
        == report["evaluated_pairs"] * 2,
        "Unexpected ambiguity reference comparison count.",
    )

    require(
        len(report["experiment_records"])
        == report["successful_experiments"],
        "Ambiguity experiment record count mismatch.",
    )

    strict_difference = (
        candidate["mean_strict_f1"]
        - baseline["mean_strict_f1"]
    ) * 100

    best_difference = (
        candidate["mean_best_f1"]
        - baseline["mean_best_f1"]
    ) * 100

    require(
        close(
            strict_difference,
            report["strict_difference_pp"],
        ),
        "Strict ambiguity improvement mismatch.",
    )

    require(
        close(
            best_difference,
            report["best_difference_pp"],
        ),
        "Best-reference improvement mismatch.",
    )

    require(
        report["academic_review"][
            "references_defined_before_live_evaluation"
        ] is True,
        "Ambiguity references were not frozen in advance.",
    )

    print("[PASS] Semantic ambiguity robustness suite")

    return {
        "suite_key": "semantic_ambiguity",
        "title": "Semantic ambiguity robustness",
        "evaluation_method": "multi_reference_pairwise",
        "successful_experiments": report[
            "successful_experiments"
        ],
        "concept_instances": report["concept_instances"],
        "evaluated_pairs": report["evaluated_pairs"],
        "reference_pair_comparisons": report[
            "reference_pair_comparisons"
        ],
        "configurations": configurations,
        "baseline_mean_strict_f1": baseline[
            "mean_strict_f1"
        ],
        "candidate_mean_strict_f1": candidate[
            "mean_strict_f1"
        ],
        "baseline_mean_best_f1": baseline["mean_best_f1"],
        "candidate_mean_best_f1": candidate["mean_best_f1"],
        "strict_difference_pp": strict_difference,
        "best_difference_pp": best_difference,
        "acceptance": report["acceptance"],
        "academic_review": report["academic_review"],
        "subject_results": report["subject_results"],
        "inter_run_consistency": report[
            "inter_run_consistency"
        ],
        "failed_attempts": report["failed_attempts"],
        "interrupted_attempts": report[
            "interrupted_attempts"
        ],
        "nonexact_experiment_count": len(
            report["nonexact_experiments"]
        ),
        "limitations": report["limitations"],
    }


def build_comparison_rows(suites):
    rows = []

    for key, suite in suites.items():
        if key == "semantic_ambiguity":
            rows.extend([
                {
                    "suite": key,
                    "title": "Semantic ambiguity — strict",
                    "metric": "mean_strict_f1",
                    "baseline": suite[
                        "baseline_mean_strict_f1"
                    ],
                    "candidate": suite[
                        "candidate_mean_strict_f1"
                    ],
                    "difference_pp": suite[
                        "strict_difference_pp"
                    ],
                },
                {
                    "suite": key,
                    "title": "Semantic ambiguity — best reference",
                    "metric": "mean_best_reference_f1",
                    "baseline": suite[
                        "baseline_mean_best_f1"
                    ],
                    "candidate": suite[
                        "candidate_mean_best_f1"
                    ],
                    "difference_pp": suite[
                        "best_difference_pp"
                    ],
                },
            ])
        else:
            rows.append({
                "suite": key,
                "title": suite["title"],
                "metric": "mean_pairwise_f1",
                "baseline": suite["baseline_mean_f1"],
                "candidate": suite["candidate_mean_f1"],
                "difference_pp": suite[
                    "candidate_difference_pp"
                ],
            })

    return rows


def build_configuration_coverage(suites):
    coverage = {}

    for suite in suites.values():
        for name, metrics in suite["configurations"].items():
            entry = coverage.setdefault(
                name,
                {
                    "experiments": 0,
                    "concept_instances": 0,
                    "evaluated_pairs": 0,
                },
            )

            entry["experiments"] += metrics["experiments"]

            entry["concept_instances"] += metrics[
                "concept_instances"
            ]

            if suite["evaluation_method"] == (
                "multi_reference_pairwise"
            ):
                pairs = metrics[
                    "strict_pair_metrics"
                ]["total_pairs"]
            else:
                pairs = metrics["total_pairs"]

            entry["evaluated_pairs"] += pairs

    return coverage


def build_decision_checks(reports, suites):
    checks = []

    def add(name, passed, evidence):
        checks.append({
            "criterion": name,
            "passed": bool(passed),
            "evidence": evidence,
        })

    chronology_checks = reports[
        "chronology"
    ]["decision_checks"]

    add(
        "Chronology engineering checks",
        all(value is True for value in chronology_checks.values()),
        chronology_checks,
    )

    add(
        "Noise acceptance",
        reports["noise"]["acceptance"][
            "aggregate_acceptance_passed"
        ],
        reports["noise"]["acceptance"],
    )

    add(
        "Semantic ambiguity acceptance",
        reports["ambiguity"]["acceptance"][
            "aggregate_acceptance_passed"
        ],
        reports["ambiguity"]["acceptance"],
    )

    retention_values = [
        metrics["mean_concept_retention"]
        for suite in suites.values()
        for metrics in suite["configurations"].values()
    ]

    minimum_retention = min(retention_values)

    add(
        "Reported mean concept retention",
        all(close(value, 1.0) for value in retention_values),
        {"minimum_reported_mean_retention": minimum_retention},
    )

    add(
        "Source production decisions remain unselected",
        all(
            report["production_configuration_selected"]
            is False
            for report in reports.values()
        ),
        {"production_configuration_selected": False},
    )

    return checks, minimum_retention


def build_tradeoffs(suites):
    held_out = suites["held_out_evaluation"]
    noise = suites["noise_robustness"]
    ambiguity = suites["semantic_ambiguity"]

    baseline = ambiguity["configurations"][BASELINE]
    candidate = ambiguity["configurations"][CANDIDATE]

    baseline_latency = baseline["mean_latency_seconds"]
    candidate_latency = candidate["mean_latency_seconds"]

    latency_change = (
        (candidate_latency - baseline_latency)
        / baseline_latency * 100
        if baseline_latency > 0
        else None
    )

    return {
        "held_out_difference_pp": held_out[
            "candidate_difference_pp"
        ],
        "noise_level_regressions": [
            {
                "noise_level": level,
                "difference_pp": result[
                    "candidate_difference_pp"
                ],
            }
            for level, result
            in noise["noise_level_results"].items()
            if result["candidate_difference_pp"] < -1e-9
        ],
        "noise_subject_regressions": [
            {
                "subject": subject,
                "difference_pp": result[
                    "candidate_difference_pp"
                ],
            }
            for subject, result
            in noise["subject_results"].items()
            if result["candidate_difference_pp"] < -1e-9
        ],
        "noise_exact_partition_matches": {
            BASELINE: noise["configurations"][BASELINE][
                "exact_partition_matches"
            ],
            CANDIDATE: noise["configurations"][CANDIDATE][
                "exact_partition_matches"
            ],
        },
        "ambiguity_latency": {
            "baseline_seconds": baseline_latency,
            "candidate_seconds": candidate_latency,
            "relative_change_percent": latency_change,
        },
        "ambiguity_reference_adjustment_pp": {
            BASELINE: baseline["mean_ambiguity_adjustment_pp"],
            CANDIDATE: candidate["mean_ambiguity_adjustment_pp"],
        },
        "independent_expert_review": ambiguity[
            "academic_review"
        ]["independent_expert_review"],
    }


def build_report(reports, provenance):
    suites = build_chronology_suites(
        reports["chronology"]
    )

    suites["noise_robustness"] = build_noise_suite(
        reports["noise"]
    )

    suites["semantic_ambiguity"] = build_ambiguity_suite(
        reports["ambiguity"]
    )

    totals = {
        "suite_count": len(suites),
        "successful_experiments": sum(
            suite["successful_experiments"]
            for suite in suites.values()
        ),
        "concept_instances": sum(
            suite["concept_instances"]
            for suite in suites.values()
        ),
        "evaluated_pairs": sum(
            suite["evaluated_pairs"]
            for suite in suites.values()
        ),
        "ambiguity_reference_pair_comparisons": (
            suites["semantic_ambiguity"][
                "reference_pair_comparisons"
            ]
        ),
    }

    expected_totals = {
        "suite_count": 6,
        "successful_experiments": 119,
        "concept_instances": 1146,
        "evaluated_pairs": 4989,
        "ambiguity_reference_pair_comparisons": 1620,
    }

    require(
        totals == expected_totals,
        f"Unexpected consolidated totals: {totals}",
    )

    coverage = build_configuration_coverage(suites)

    for key in (
        "concept_instances",
        "evaluated_pairs",
    ):
        require(
            sum(
                item[key]
                for item in coverage.values()
            ) == totals[key],
            f"Configuration coverage mismatch: {key}",
        )

    require(
        sum(
            item["experiments"]
            for item in coverage.values()
        ) == totals["successful_experiments"],
        "Configuration experiment coverage mismatch.",
    )

    checks, minimum_retention = build_decision_checks(
        reports,
        suites,
    )

    all_passed = all(
        check["passed"] for check in checks
    )

    limitations = [
        (
            "The six suites are heterogeneous and do not "
            "support a universal pooled F1 score."
        ),
        (
            "Repeated runs, reused concepts and perturbed "
            "datasets are not independent observations."
        ),
        (
            "The chronology development set informed "
            "prompt configuration design."
        ),
        (
            "The real lecture reference is a keyword-based "
            "baseline, not independent academic annotation."
        ),
        (
            "Synthetic explanation noise does not reproduce "
            "the complete distribution of real ASR errors."
        ),
        (
            "Noise perturbations can change meaning rather "
            "than merely introducing surface corruption."
        ),
        (
            "Ambiguity references received provisional "
            "assistant-assisted review, not independent "
            "expert validation."
        ),
        (
            "Best-reference scoring accepts only the frozen "
            "alternatives and is not exhaustive academic "
            "ground truth."
        ),
        (
            "Timestamp-hidden prompts retain sequential "
            "concept identifiers and input ordering."
        ),
        (
            "The evaluation measures topic grouping of "
            "extracted concepts, not end-to-end lecture "
            "summarisation accuracy."
        ),
        (
            "Latency observations are descriptive and may "
            "depend on API and service conditions."
        ),
        (
            "Selected successful experiments are not the "
            "same as total underlying API requests."
        ),
        (
            "The consolidated report validates source "
            "fingerprints and aggregate consistency; it "
            "does not rerun every historical prediction."
        ),
    ]

    return {
        "experiment_type": "consolidated_topic_grouping_robustness",
        "model": EXPECTED_MODEL,
        "source_reports": provenance,
        "totals": totals,
        "configuration_coverage": coverage,
        "minimum_reported_mean_concept_retention": (
            minimum_retention
        ),
        "suites": suites,
        "comparison_rows": build_comparison_rows(suites),
        "chronology_analysis": reports[
            "chronology"
        ]["chronology_analysis"],
        "tradeoffs": build_tradeoffs(suites),
        "consolidated_checks": {
            "checks": checks,
            "checks_passed": sum(
                check["passed"] for check in checks
            ),
            "total_checks": len(checks),
            "aggregate_checks_passed": all_passed,
        },
        "leading_candidate": (
            CANDIDATE if all_passed else None
        ),
        "eligible_for_production_selection_review": all_passed,
        "production_configuration_selected": False,
        "pooled_overall_f1": None,
        "limitations": limitations,
        "source_report_limitations": {
            key: report["limitations"]
            for key, report in reports.items()
        },
        "next_phase": "production_candidate_selection",
    }


def build_markdown(report):
    totals = report["totals"]
    suites = report["suites"]
    tradeoffs = report["tradeoffs"]

    lines = [
        "# Consolidated Topic Grouping Robustness Evaluation",
        "",
        "## Executive summary",
        "",
        (
            "This report consolidates chronology, regression, "
            "explanation noise and semantic ambiguity "
            "evaluations of AI-assisted lecture topic grouping."
        ),
        "",
        f"Model: `{report['model']}`",
        "",
        f"Leading candidate: `{report['leading_candidate']}`",
        "",
        "Production configuration selected: **No**.",
        "",
        "## Experimental coverage",
        "",
        "| Metric | Total |",
        "|---|---:|",
        f"| Evaluation suites | {totals['suite_count']} |",
        (
            "| Successful experiments | "
            f"{totals['successful_experiments']} |"
        ),
        (
            "| Concept instances | "
            f"{totals['concept_instances']:,} |"
        ),
        (
            "| Evaluated concept pairs | "
            f"{totals['evaluated_pairs']:,} |"
        ),
        (
            "| Ambiguity reference-pair comparisons | "
            f"{totals['ambiguity_reference_pair_comparisons']:,} |"
        ),
        "",
        (
            "Reference-pair comparisons are reported separately "
            "and are not added to the evaluated-pair total."
        ),
        "",
        "| Suite | Experiments | Concepts | Pairs |",
        "|---|---:|---:|---:|",
    ]

    for suite in suites.values():
        lines.append(
            f"| {suite['title']} "
            f"| {suite['successful_experiments']} "
            f"| {suite['concept_instances']} "
            f"| {suite['evaluated_pairs']} |"
        )

    lines.extend([
        "",
        "## Configuration coverage",
        "",
        "| Configuration | Experiments | Concepts | Pairs |",
        "|---|---:|---:|---:|",
    ])

    for name, item in report[
        "configuration_coverage"
    ].items():
        lines.append(
            f"| `{name}` "
            f"| {item['experiments']} "
            f"| {item['concept_instances']} "
            f"| {item['evaluated_pairs']} |"
        )

    lines.extend([
        "",
        "## Comparative performance",
        "",
        "| Evaluation | V1 mean F1 | V3 mean F1 | Difference |",
        "|---|---:|---:|---:|",
    ])

    for row in report["comparison_rows"]:
        lines.append(
            f"| {row['title']} "
            f"| {percent(row['baseline'])} "
            f"| {percent(row['candidate'])} "
            f"| {percentage_points(row['difference_pp'])} |"
        )

    lines.extend([
        "",
        (
            "The two ambiguity scoring rows describe the same "
            "experiments. No pooled overall F1 is calculated."
        ),
        "",
        "## Chronology robustness",
        "",
    ])

    chronology = report["chronology_analysis"]

    lines.extend([
        (
            "- Semantic-first prompting improvement: "
            f"{percentage_points(chronology['semantic_first_improvement_pp'])}."
        ),
        (
            "- Additional timestamp removal improvement: "
            f"{percentage_points(chronology['timestamp_removal_improvement_pp'])}."
        ),
        (
            "- Total candidate improvement: "
            f"{percentage_points(chronology['total_improvement_pp'])}."
        ),
        (
            "- False-positive reduction: "
            f"{percent(chronology['false_positive_reduction'])}."
        ),
        (
            "- False-negative reduction: "
            f"{percent(chronology['false_negative_reduction'])}."
        ),
        "",
        (
            "These are descriptive contrasts between tested "
            "configurations, not isolated causal estimates."
        ),
        "",
        "## Explanation noise robustness",
        "",
        "| Noise level | V1 mean F1 | V3 mean F1 | Difference |",
        "|---|---:|---:|---:|",
    ])

    noise = suites["noise_robustness"]

    for level, result in noise[
        "noise_level_results"
    ].items():
        lines.append(
            f"| {level.title()} "
            f"| {percent(result[BASELINE]['mean_f1'])} "
            f"| {percent(result[CANDIDATE]['mean_f1'])} "
            f"| {percentage_points(result['candidate_difference_pp'])} |"
        )

    lines.extend([
        "",
        "## Semantic ambiguity robustness",
        "",
        "| Metric | V1 | V3 |",
        "|---|---:|---:|",
    ])

    ambiguity = suites["semantic_ambiguity"]
    baseline = ambiguity["configurations"][BASELINE]
    candidate = ambiguity["configurations"][CANDIDATE]

    for label, key in (
        ("Primary exact matches", "primary_exact_matches"),
        ("Alternative exact matches", "alternative_exact_matches"),
        ("No exact match", "no_exact_matches"),
    ):
        lines.append(
            f"| {label} | {baseline[key]} | {candidate[key]} |"
        )

    lines.extend([
        (
            "| Mean best-reference F1 "
            f"| {percent(baseline['mean_best_f1'])} "
            f"| {percent(candidate['mean_best_f1'])} |"
        ),
        (
            "| Mean inter-run F1 "
            f"| {percent(ambiguity['inter_run_consistency'][BASELINE]['mean_inter_run_f1'])} "
            f"| {percent(ambiguity['inter_run_consistency'][CANDIDATE]['mean_inter_run_f1'])} |"
        ),
        "",
        (
            "An exact alternative-reference match is accepted "
            "only when it matches a reference defined before "
            "live evaluation."
        ),
        "",
        "## Negative findings and trade-offs",
        "",
        (
            "- Held-out mean F1 difference: "
            f"{percentage_points(tradeoffs['held_out_difference_pp'])}."
        ),
    ])

    for result in tradeoffs["noise_level_regressions"]:
        lines.append(
            f"- Noise regression ({result['noise_level']}): "
            f"{percentage_points(result['difference_pp'])}."
        )

    for result in tradeoffs["noise_subject_regressions"]:
        lines.append(
            f"- Noise subject regression ({result['subject']}): "
            f"{percentage_points(result['difference_pp'])}."
        )

    exact = tradeoffs["noise_exact_partition_matches"]

    lines.append(
        "- Noise exact partitions: "
        f"V1={exact[BASELINE]}, V3={exact[CANDIDATE]}."
    )

    latency = tradeoffs["ambiguity_latency"]

    lines.append(
        "- Ambiguity mean latency: "
        f"V1={latency['baseline_seconds']:.3f}s, "
        f"V3={latency['candidate_seconds']:.3f}s."
    )

    if latency["relative_change_percent"] is not None:
        lines.append(
            "- Relative ambiguity latency change: "
            f"{latency['relative_change_percent']:+.2f}%."
        )

    lines.extend([
        "",
        "## Consolidated engineering checks",
        "",
        "| Check | Status |",
        "|---|---|",
    ])

    for check in report[
        "consolidated_checks"
    ]["checks"]:
        status = "PASS" if check["passed"] else "FAIL"

        lines.append(
            f"| {check['criterion']} | {status} |"
        )

    lines.extend([
        "",
        "## Source provenance",
        "",
    ])

    for name, source in report["source_reports"].items():
        lines.extend([
            f"### {name.title()}",
            "",
            f"- Path: `{source['path']}`",
            f"- SHA-256: `{source['sha256']}`",
            "",
        ])

    lines.extend([
        "## Limitations",
        "",
    ])

    for limitation in report["limitations"]:
        lines.append(f"- {limitation}")

    lines.extend([
        "",
        "## Conclusion",
        "",
    ])

    if report["eligible_for_production_selection_review"]:
        lines.append(
            "V3 remains the leading candidate and is eligible "
            "for a separate production selection review. "
            "The consolidated evidence supports further "
            "integration work, subject to the documented "
            "limitations and trade-offs."
        )
    else:
        lines.append(
            "One or more consolidated checks failed. "
            "Production selection should not proceed until "
            "the failures have been investigated."
        )

    lines.extend([
        "",
        "**No production configuration has been selected.**",
        "",
    ])

    return "\n".join(lines)


def verify_sources_unchanged(provenance, suites):
    for source in provenance.values():
        path = BACKEND_DIR / source["path"]

        require(
            hash_file(path) == source["sha256"],
            f"Source report changed: {path}",
        )

    for key in CHRONOLOGY_SUITE_KEYS:
        suite = suites[key]

        require(
            hash_file(
                BACKEND_DIR / suite["source_report"]
            ) == suite["source_sha256"],
            f"Underlying chronology source changed: {key}",
        )


def print_report(report):
    totals = report["totals"]

    print("\nCONSOLIDATED EXPERIMENTAL COVERAGE")
    print("=" * 75)

    print(f"Evaluation suites: {totals['suite_count']}")
    print(
        "Successful experiments: "
        f"{totals['successful_experiments']}"
    )
    print(
        "Concept instances: "
        f"{totals['concept_instances']}"
    )
    print(f"Evaluated pairs: {totals['evaluated_pairs']}")
    print(
        "Ambiguity reference-pair comparisons: "
        f"{totals['ambiguity_reference_pair_comparisons']}"
    )

    print("\nCONFIGURATION COVERAGE")
    print("=" * 75)

    for name, item in report[
        "configuration_coverage"
    ].items():
        print(
            f"{name}: "
            f"{item['experiments']} experiments | "
            f"{item['concept_instances']} concepts | "
            f"{item['evaluated_pairs']} pairs"
        )

    print("\nCOMPARATIVE PERFORMANCE")
    print("=" * 75)

    for row in report["comparison_rows"]:
        print(
            f"{row['title']}: "
            f"V1={percent(row['baseline'])} | "
            f"V3={percent(row['candidate'])} | "
            f"{percentage_points(row['difference_pp'])}"
        )

    print("\nNEGATIVE FINDINGS AND TRADE-OFFS")
    print("=" * 75)

    tradeoffs = report["tradeoffs"]

    print(
        "Held-out difference: "
        f"{percentage_points(tradeoffs['held_out_difference_pp'])}"
    )

    for item in tradeoffs["noise_level_regressions"]:
        print(
            f"Noise level {item['noise_level']}: "
            f"{percentage_points(item['difference_pp'])}"
        )

    for item in tradeoffs["noise_subject_regressions"]:
        print(
            f"Noise subject {item['subject']}: "
            f"{percentage_points(item['difference_pp'])}"
        )

    latency = tradeoffs["ambiguity_latency"]

    print(
        "Ambiguity latency: "
        f"V1={latency['baseline_seconds']:.3f}s | "
        f"V3={latency['candidate_seconds']:.3f}s"
    )

    print("\nCONSOLIDATED CHECKS")
    print("=" * 75)

    checks = report["consolidated_checks"]

    for check in checks["checks"]:
        status = "PASS" if check["passed"] else "FAIL"
        print(f"[{status}] {check['criterion']}")

    print("\nFINAL CONSOLIDATED EVALUATION")
    print("=" * 75)

    print(
        "Checks passed: "
        f"{checks['checks_passed']}/{checks['total_checks']}"
    )

    print(
        "Minimum reported mean concept retention: "
        f"{percent(report['minimum_reported_mean_concept_retention'])}"
    )

    print(
        "Leading candidate: "
        f"{report['leading_candidate']}"
    )

    print(
        "Eligible for production selection review: "
        f"{report['eligible_for_production_selection_review']}"
    )

    print("Pooled overall F1: NOT CALCULATED")
    print("Independent expert review: NOT PERFORMED")
    print("Production configuration selected: False")
    print("Source fingerprints unchanged: PASS")
    print("API requests: 0")


def main():
    print("CONSOLIDATED TOPIC GROUPING ROBUSTNESS")
    print("=" * 75)

    reports, provenance = load_source_reports()

    report = build_report(
        reports,
        provenance,
    )

    markdown = build_markdown(report)

    verify_sources_unchanged(
        provenance,
        report["suites"],
    )

    save_json(JSON_OUTPUT, report)
    save_text(MARKDOWN_OUTPUT, markdown)

    require(
        load_json(JSON_OUTPUT) == report,
        "Saved consolidated JSON failed verification.",
    )

    verify_sources_unchanged(
        provenance,
        report["suites"],
    )

    print_report(report)

    print("\nJSON report:")
    print(JSON_OUTPUT)

    print("\nMarkdown report:")
    print(MARKDOWN_OUTPUT)

    print("\nReport SHA-256:")
    print(hash_file(JSON_OUTPUT))

    print("\nConsolidated robustness report generated.")

    if not report["consolidated_checks"][
        "aggregate_checks_passed"
    ]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
