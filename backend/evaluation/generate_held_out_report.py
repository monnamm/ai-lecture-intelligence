
import json

from pathlib import Path
from statistics import mean
from itertools import combinations

from evaluation.freeze_held_out_evaluation import (
    freeze_or_verify,
    hash_file,
    MANIFEST_PATH,
)

from evaluation.run_frozen_held_out_evaluation import (
    validate_successful_record,
    EXPECTED_MANIFEST_SHA256,
)

from evaluation.aggregate_prompt_comparison import (
    aggregate_metrics,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent

RESULTS_DIR = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "prompt_comparison"
)

EXECUTION_PATH = (
    RESULTS_DIR
    / "held_out_execution_manifest.json"
)

JSON_OUTPUT = (
    RESULTS_DIR
    / "held_out_evaluation_report.json"
)

MARKDOWN_OUTPUT = (
    PROJECT_DIR
    / "docs"
    / "held_out_topic_grouping_evaluation.md"
)

BASELINE = "v1_baseline"
CANDIDATE = "v3_timestamp_hidden"


def load_json(path):

    return json.loads(
        path.read_text(encoding="utf-8")
    )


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


def build_membership(summary):

    membership = {}
    names = {}

    for section_number, section in enumerate(
        summary["sections"]
    ):

        for concept in section["concepts"]:

            concept_id = concept["concept_id"]

            if concept_id in membership:

                raise ValueError(
                    f"Duplicate concept: {concept_id}"
                )

            membership[concept_id] = section_number
            names[concept_id] = concept["concept"]

    return membership, names


def analyse_disagreements(result):

    reference, names = build_membership(
        result["reference"]
    )

    prediction, predicted_names = build_membership(
        result["prediction"]
    )

    assert set(reference) == set(prediction)
    assert names == predicted_names

    false_positives = []
    false_negatives = []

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
            "concept_names": [
                names[first],
                names[second],
            ],
        }

        if prediction_same and not reference_same:

            false_positives.append(pair)

        elif reference_same and not prediction_same:

            false_negatives.append(pair)

    metrics = result["metrics"]

    assert len(false_positives) == (
        metrics["false_positive"]
    )

    assert len(false_negatives) == (
        metrics["false_negative"]
    )

    if false_positives and false_negatives:

        classification = "mixed_disagreement"

    elif false_positives:

        classification = "under_segmentation"

    elif false_negatives:

        classification = "over_segmentation"

    else:

        classification = "exact_partition"

    return {
        "classification": classification,
        "false_positive_pairs": false_positives,
        "false_negative_pairs": false_negatives,
    }


def validate_execution(manifest, execution):

    assert execution["frozen_manifest_sha256"] == (
        EXPECTED_MANIFEST_SHA256
    )

    assert execution["frozen_at"] == (
        manifest["frozen_at"]
    )

    assert execution["model"] == manifest["model"]

    assert execution["acceptance_criteria"] == (
        manifest["acceptance_criteria"]
    )

    entries = {
        entry["dataset_name"]: entry
        for entry in manifest["datasets"]
    }

    expected_keys = {
        (dataset_name, configuration)
        for dataset_name in entries
        for configuration in manifest["configurations"]
    }

    records = execution["selected_records"]

    observed_keys = set()

    for record in records:

        result = record["result"]

        dataset_name = result["dataset_name"]
        configuration = result["configuration"]

        key = (dataset_name, configuration)

        assert key not in observed_keys
        assert key in expected_keys

        observed_keys.add(key)

        saved_path = (
            BACKEND_DIR / record["result_path"]
        )

        assert load_json(saved_path) == result

        assert result["started_at"] >= (
            manifest["frozen_at"]
        )

        validate_successful_record(
            record,
            entries[dataset_name],
            configuration,
            manifest["model"],
        )

        print(
            f"[PASS] {result['subject']} | "
            f"{configuration}"
        )

    assert observed_keys == expected_keys

    assert len(records) == (
        execution["successful_experiments"]
    )

    assert sum(
        record["result"]["metrics"]["total_concepts"]
        for record in records
    ) == manifest["totals"]["concept_instances"]

    assert sum(
        record["result"]["metrics"]["total_pairs"]
        for record in records
    ) == manifest["totals"]["evaluated_pairs"]

    return records


def build_report(manifest, execution, records):

    criteria = manifest["acceptance_criteria"]

    baseline_records = [
        record
        for record in records
        if record["result"]["configuration"] == BASELINE
    ]

    candidate_records = [
        record
        for record in records
        if record["result"]["configuration"] == CANDIDATE
    ]

    baseline_metrics = aggregate_metrics(
        baseline_records
    )

    candidate_metrics = aggregate_metrics(
        candidate_records
    )

    subject_results = []

    for entry in manifest["datasets"]:

        dataset_name = entry["dataset_name"]

        baseline = next(
            record["result"]
            for record in baseline_records
            if record["result"]["dataset_name"]
            == dataset_name
        )

        candidate = next(
            record["result"]
            for record in candidate_records
            if record["result"]["dataset_name"]
            == dataset_name
        )

        baseline_f1 = baseline["metrics"]["pairwise_f1"]

        candidate_f1 = candidate["metrics"]["pairwise_f1"]

        difference_pp = (
            candidate_f1 - baseline_f1
        ) * 100

        subject_results.append({
            "subject": entry["subject"],
            "dataset_name": dataset_name,
            "baseline_f1": baseline_f1,
            "candidate_f1": candidate_f1,
            "difference_pp": difference_pp,
            "baseline_disagreements":
                analyse_disagreements(baseline),
            "candidate_disagreements":
                analyse_disagreements(candidate),
        })

    mean_difference_pp = (
        candidate_metrics["mean_f1"]
        - baseline_metrics["mean_f1"]
    ) * 100

    minimum_candidate_f1 = min(
        item["candidate_f1"]
        for item in subject_results
    )

    maximum_subject_degradation = max(
        0.0,
        max(
            -item["difference_pp"]
            for item in subject_results
        ),
    )

    missing_concepts = sum(
        len(record["result"]["integrity"]["missing_ids"])
        for record in records
    )

    duplicate_concepts = sum(
        record["result"]["integrity"]["duplicate_concepts"]
        for record in records
    )

    modified_records = sum(
        record["result"]["integrity"]["modified_concept_records"]
        for record in records
    )

    minimum_retention = min(
        record["result"]["integrity"]["concept_retention"]
        for record in records
    )

    checks = {
        "successful_experiments":
            len(records)
            == criteria["required_successful_experiments"],

        "concept_retention":
            minimum_retention
            >= criteria["required_concept_retention"],

        "missing_concepts":
            missing_concepts
            <= criteria["maximum_missing_concepts"],

        "duplicate_concepts":
            duplicate_concepts
            <= criteria["maximum_duplicate_concepts"],

        "modified_records":
            modified_records
            <= criteria["maximum_modified_records"],

        "minimum_candidate_mean_f1":
            candidate_metrics["mean_f1"]
            >= criteria["minimum_candidate_mean_f1"],

        "minimum_candidate_subject_f1":
            minimum_candidate_f1
            >= criteria["minimum_candidate_subject_f1"],

        "maximum_mean_degradation":
            max(0.0, -mean_difference_pp)
            <= criteria["maximum_mean_degradation_pp"],

        "maximum_subject_degradation":
            maximum_subject_degradation
            <= criteria["maximum_subject_degradation_pp"],
    }

    accepted = all(checks.values())

    return {
        "experiment_type":
            "frozen_held_out_topic_grouping_evaluation",

        "model": manifest["model"],

        "frozen_at": manifest["frozen_at"],

        "frozen_manifest_sha256":
            EXPECTED_MANIFEST_SHA256,

        "execution_manifest_sha256":
            hash_file(EXECUTION_PATH),

        "dataset_count": len(manifest["datasets"]),

        "unique_concepts":
            manifest["totals"]["unique_concepts"],

        "successful_experiments": len(records),

        "historical_failed_attempts":
            execution["historical_failed_attempts"],

        "concept_instances":
            manifest["totals"]["concept_instances"],

        "evaluated_pairs":
            manifest["totals"]["evaluated_pairs"],

        "configurations": {
            BASELINE: baseline_metrics,
            CANDIDATE: candidate_metrics,
        },

        "subject_results": subject_results,

        "mean_f1_difference_pp": mean_difference_pp,

        "minimum_candidate_f1": minimum_candidate_f1,

        "maximum_subject_degradation_pp":
            maximum_subject_degradation,

        "minimum_concept_retention": minimum_retention,

        "missing_concepts": missing_concepts,

        "duplicate_concepts": duplicate_concepts,

        "modified_records": modified_records,

        "acceptance_criteria": criteria,

        "acceptance_checks": checks,

        "held_out_acceptance_passed": accepted,

        "candidate_eligible_for_further_testing":
            accepted,

        "production_configuration_selected": False,

        "experiment_records": [
            {
                "session_id": record["session_id"],
                "result_path": record["result_path"],
                "result_sha256": hash_file(
                    BACKEND_DIR / record["result_path"]
                ),
            }
            for record in records
        ],

        "limitations": [
            "Three synthetic held-out datasets.",
            "Reference partitions are manually authored "
            "and not independently reviewed.",
            "One successful run per configuration "
            "per subject.",
            "Alternative academically defensible "
            "partitions may be penalised.",
            "Section title quality is not measured.",
            "V3 hides explicit timestamps but retains "
            "chronological input order and sequential IDs.",
            "Latency includes service variability "
            "and automatic retries.",
            "Successful logical experiments do not "
            "imply that every API attempt succeeded.",
            "Evaluation measures topic grouping, "
            "not end-to-end lecture understanding.",
        ],
    }


def build_markdown(report):

    baseline = report["configurations"][BASELINE]

    candidate = report["configurations"][CANDIDATE]

    outcome = (
        "PASS"
        if report["held_out_acceptance_passed"]
        else "FAIL"
    )

    lines = [
        "# Held-Out Topic Grouping Evaluation",
        "",
        "## Executive Summary",
        "",
        f"- Model: `{report['model']}`",
        f"- Academic disciplines: {report['dataset_count']}",
        f"- Unique concepts: {report['unique_concepts']}",
        f"- Successful experiments: "
        f"{report['successful_experiments']}",
        f"- Concept instances: {report['concept_instances']}",
        f"- Pairwise decisions: {report['evaluated_pairs']}",
        f"- Frozen acceptance outcome: **{outcome}**",
        "",
        "## Methodology",
        "",
        "V1 and V3 were evaluated on three synthetic "
        "academic benchmarks not used during prompt "
        "development. Dataset files, prompt fingerprints, "
        "the model identifier and acceptance thresholds "
        "were frozen before live evaluation.",
        "",
        "Each configuration was evaluated once per "
        "subject. The first successful validated "
        "result was retained.",
        "",
        "## Aggregate Results",
        "",
        "| Metric | V1 baseline | V3 candidate |",
        "|---|---:|---:|",
    ]

    percentage_metrics = (
        ("Mean pairwise F1", "mean_f1"),
        ("Micro precision", "micro_precision"),
        ("Micro recall", "micro_recall"),
        ("Micro F1", "micro_f1"),
        ("Pooled Rand index", "pooled_rand_index"),
        ("Mean concept retention", "mean_concept_retention"),
        ("Exact partition rate", "exact_partition_rate"),
    )

    for label, key in percentage_metrics:

        lines.append(
            f"| {label} | "
            f"{baseline[key]:.2%} | "
            f"{candidate[key]:.2%} |"
        )

    for label, key in (
        ("True positives", "true_positive"),
        ("False positives", "false_positive"),
        ("False negatives", "false_negative"),
        ("True negatives", "true_negative"),
    ):

        lines.append(
            f"| {label} | "
            f"{baseline[key]} | "
            f"{candidate[key]} |"
        )

    lines.extend([
        f"| Mean latency | "
        f"{baseline['mean_latency_seconds']:.3f} s | "
        f"{candidate['mean_latency_seconds']:.3f} s |",
        "",
        "## Results by Subject",
        "",
        "| Subject | V1 F1 | V3 F1 | Difference |",
        "|---|---:|---:|---:|",
    ])

    for item in report["subject_results"]:

        lines.append(
            f"| {item['subject']} | "
            f"{item['baseline_f1']:.2%} | "
            f"{item['candidate_f1']:.2%} | "
            f"{item['difference_pp']:+.2f} pp |"
        )

    lines.extend([
        "",
        "## Disagreement Analysis",
        "",
    ])

    for item in report["subject_results"]:

        lines.extend([
            f"### {item['subject']}",
            "",
        ])

        for label, key in (
            ("V1", "baseline_disagreements"),
            ("V3", "candidate_disagreements"),
        ):

            disagreement = item[key]

            lines.append(
                f"**{label}:** "
                f"{disagreement['classification']}"
            )

            lines.append("")

            for pair_type in (
                "false_positive_pairs",
                "false_negative_pairs",
            ):

                for pair in disagreement[pair_type]:

                    first, second = pair["concept_names"]

                    lines.append(
                        f"- {pair_type}: "
                        f"{first} — {second}"
                    )

            lines.append("")

    lines.extend([
        "## Frozen Acceptance Criteria",
        "",
        "| Check | Result |",
        "|---|---|",
    ])

    for name, passed in report["acceptance_checks"].items():

        status = "PASS" if passed else "FAIL"

        lines.append(
            f"| {name} | {status} |"
        )

    lines.extend([
        "",
        f"**Overall acceptance: {outcome}**",
        "",
        "## Limitations",
        "",
    ])

    for limitation in report["limitations"]:

        lines.append(f"- {limitation}")

    lines.extend([
        "",
        "## Engineering Decision",
        "",
        (
            "V3 qualifies for further robustness testing."
            if report["held_out_acceptance_passed"]
            else
            "V3 does not satisfy the frozen acceptance "
            "criteria and requires further investigation."
        ),
        "",
        "No production configuration has been selected.",
        "",
        "## Reproducibility",
        "",
        f"- Frozen at: `{report['frozen_at']}`",
        "- Frozen manifest SHA-256:",
        f"  `{report['frozen_manifest_sha256']}`",
        "- Execution manifest SHA-256:",
        f"  `{report['execution_manifest_sha256']}`",
        "",
    ])

    return "\n".join(lines)


def main():

    print("HELD-OUT EVALUATION REPORT")
    print("=" * 60)

    assert MANIFEST_PATH.is_file()

    assert hash_file(MANIFEST_PATH) == (
        EXPECTED_MANIFEST_SHA256
    )

    manifest = freeze_or_verify()

    execution = load_json(EXECUTION_PATH)

    print("\nEXPERIMENT VALIDATION")
    print("=" * 60)

    records = validate_execution(
        manifest,
        execution,
    )

    report = build_report(
        manifest,
        execution,
        records,
    )

    print("\nAGGREGATE RESULTS")
    print("=" * 60)

    for configuration, metrics in (
        report["configurations"].items()
    ):

        print(f"\n{configuration}")

        for key in (
            "mean_f1",
            "micro_precision",
            "micro_recall",
            "micro_f1",
            "pooled_rand_index",
            "exact_partition_rate",
        ):

            print(f"{key}: {metrics[key]:.2%}")

        print(
            "Mean latency:",
            f"{metrics['mean_latency_seconds']:.3f} s",
        )

    print("\nSUBJECT RESULTS")
    print("=" * 60)

    for item in report["subject_results"]:

        print(
            f"{item['subject']} | "
            f"V1: {item['baseline_f1']:.2%} | "
            f"V3: {item['candidate_f1']:.2%} | "
            f"Difference: {item['difference_pp']:+.2f} pp"
        )

        print(
            "V3 disagreement:",
            item["candidate_disagreements"]["classification"],
        )

        for pair in item["candidate_disagreements"][
            "false_negative_pairs"
        ]:

            print(
                "  False negative:",
                " / ".join(pair["concept_names"]),
            )

    print("\nFROZEN ACCEPTANCE CHECKS")
    print("=" * 60)

    for name, passed in report["acceptance_checks"].items():

        status = "PASS" if passed else "FAIL"

        print(f"[{status}] {name}")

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

    assert hash_file(MANIFEST_PATH) == (
        EXPECTED_MANIFEST_SHA256
    )

    print("\nFINAL VALIDATION")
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
        "Acceptance checks passed:",
        sum(report["acceptance_checks"].values()),
        "/",
        len(report["acceptance_checks"]),
    )

    print(
        "Held-out acceptance:",
        "PASS"
        if report["held_out_acceptance_passed"]
        else "FAIL",
    )

    print("Production configuration selected: False")
    print("API requests: 0")

    print("\nJSON report:")
    print(JSON_OUTPUT)

    print("\nMarkdown report:")
    print(MARKDOWN_OUTPUT)

    print("\nHeld-out evaluation report generated.")


if __name__ == "__main__":
    main()
