"""
Offline comparative evaluation of concept-merging algorithms.

Positive prediction: removal of the second concept.
Negative prediction: preservation of the second concept.

No external AI services are used.
"""

import json

from pathlib import Path
from hashlib import sha256
from collections import Counter
from copy import deepcopy

from lecture_merger import merge_chunk_summaries

from lecture_merger_experimental import (
    MERGER_VERSION,
    merge_chunk_summaries_conservative,
)


ROOT = Path(__file__).resolve().parent.parent

BENCHMARK = (
    ROOT
    / "evaluation"
    / "merger_datasets"
    / "labelled_benchmark_v1.json"
)

EXPECTED_SHA256 = (
    "d65b6801c3254ba76ae7f9873a1dd350797098da18e85fcfe325c1cc0d576fbd"
)

OUTPUT = (
    ROOT
    / "data"
    / "evaluation_results"
    / "concept_merging"
    / "comparative_report_v1.json"
)

ALGORITHMS = {
    "v1_baseline": merge_chunk_summaries,
    "v2_1_conservative": (
        merge_chunk_summaries_conservative
    ),
}


def fingerprint(path):
    return sha256(path.read_bytes()).hexdigest()


def safe_divide(numerator, denominator):
    if denominator == 0:
        return None

    return numerator / denominator


def calculate_metrics(results):
    counts = Counter(
        result["outcome"]
        for result in results
    )

    tp = counts["TP"]
    fp = counts["FP"]
    fn = counts["FN"]
    tn = counts["TN"]

    total = tp + fp + fn + tn

    precision = safe_divide(tp, tp + fp)
    recall = safe_divide(tp, tp + fn)

    return {
        "case_count": total,
        "true_positives": tp,
        "false_positives": fp,
        "false_negatives": fn,
        "true_negatives": tn,
        "precision": precision,
        "recall": recall,
        "f1": safe_divide(
            2 * tp,
            2 * tp + fp + fn,
        ),
        "accuracy": safe_divide(
            tp + tn,
            total,
        ),
        "knowledge_preservation": safe_divide(
            tn,
            tn + fp,
        ),
        "false_removal_rate": safe_divide(
            fp,
            fp + tn,
        ),
    }


def load_benchmark():
    actual_hash = fingerprint(BENCHMARK)

    if actual_hash != EXPECTED_SHA256:
        raise ValueError(
            "Benchmark fingerprint mismatch"
        )

    benchmark = json.loads(
        BENCHMARK.read_text(encoding="utf-8")
    )

    cases = benchmark["cases"]

    assert benchmark["benchmark_version"] == "1.0.0"
    assert benchmark["merge_window_seconds"] == 300
    assert len(cases) == 48

    assert len({
        case["case_id"] for case in cases
    }) == 48

    assert all(
        type(case["expected_removal"]) is bool
        for case in cases
    )

    labels = Counter(
        case["expected_removal"]
        for case in cases
    )

    assert labels == {True: 18, False: 30}

    domains = Counter(
        case["domain"] for case in cases
    )

    assert len(domains) == 6
    assert all(count == 8 for count in domains.values())

    return benchmark


def evaluate_case(case, merger, window):
    chunks = deepcopy(case["chunk_summaries"])
    original = deepcopy(chunks)

    assert len(chunks) == 2

    assert all(
        len(chunk["key_concepts"]) == 1
        for chunk in chunks
    )

    source_records = {}

    for chunk in chunks:
        for item in chunk["key_concepts"]:
            source_records[chunk["chunk_id"]] = item

    result = merger(
        chunks,
        merge_window_seconds=window,
    )

    assert chunks == original, (
        "Merger modified its input"
    )

    retained = result["key_concepts"]

    assert result["chunk_count"] == 2
    assert result["concept_count"] == len(retained)
    assert len(retained) in (1, 2)

    retained_sources = [
        item["source_chunk"]
        for item in retained
    ]

    assert len(retained_sources) == len(
        set(retained_sources)
    )

    assert set(retained_sources).issubset(
        source_records
    )

    assert 1 in retained_sources, (
        "Original concept unexpectedly removed"
    )

    for item in retained:
        source = source_records[item["source_chunk"]]

        for field in (
            "concept",
            "explanation",
            "timestamp",
        ):
            assert item[field] == source[field], (
                f"Concept field modified: {field}"
            )

    predicted_removal = 2 not in retained_sources
    expected_removal = case["expected_removal"]

    if predicted_removal:
        outcome = "TP" if expected_removal else "FP"
    else:
        outcome = "FN" if expected_removal else "TN"

    return {
        "case_id": case["case_id"],
        "domain": case["domain"],
        "category": case["category"],
        "expected_removal": expected_removal,
        "predicted_removal": predicted_removal,
        "outcome": outcome,
        "retained_sources": retained_sources,
        "first_concept": source_records[1]["concept"],
        "second_concept": source_records[2]["concept"],
    }


def evaluate_algorithm(benchmark, merger):
    results = [
        evaluate_case(
            case,
            merger,
            benchmark["merge_window_seconds"],
        )
        for case in benchmark["cases"]
    ]

    domains = sorted({
        result["domain"]
        for result in results
    })

    categories = sorted({
        result["category"]
        for result in results
    })

    return {
        "overall": calculate_metrics(results),

        "by_domain": {
            domain: calculate_metrics([
                result
                for result in results
                if result["domain"] == domain
            ])
            for domain in domains
        },

        "by_category": {
            category: calculate_metrics([
                result
                for result in results
                if result["category"] == category
            ])
            for category in categories
        },

        "case_results": results,
    }


def percentage(value):
    if value is None:
        return "N/A"

    return f"{value * 100:.2f}%"


def print_algorithm_results(name, report):
    metrics = report["overall"]

    print("\n" + "=" * 65)
    print(name.upper())
    print("=" * 65)

    for field in (
        "true_positives",
        "false_positives",
        "false_negatives",
        "true_negatives",
    ):
        print(f"{field}: {metrics[field]}")

    for field in (
        "precision",
        "recall",
        "f1",
        "accuracy",
        "knowledge_preservation",
        "false_removal_rate",
    ):
        print(
            f"{field}: "
            f"{percentage(metrics[field])}"
        )

    print("\nRESULTS BY DOMAIN")

    for domain, values in report["by_domain"].items():
        print(
            f"{domain}: "
            f"F1={percentage(values['f1'])}, "
            f"preservation="
            f"{percentage(values['knowledge_preservation'])}"
        )

    print("\nRESULTS BY CATEGORY")

    for category, values in report["by_category"].items():
        print(
            f"{category}: "
            f"{percentage(values['accuracy'])}"
        )

    print("\nINCORRECT REMOVALS")

    errors = [
        result
        for result in report["case_results"]
        if result["outcome"] == "FP"
    ]

    if not errors:
        print("None")

    for result in errors:
        print(
            f"{result['case_id']} | "
            f"{result['domain']} | "
            f"{result['category']} | "
            f"{result['second_concept']}"
        )

    print("\nMISSED DUPLICATES")

    errors = [
        result
        for result in report["case_results"]
        if result["outcome"] == "FN"
    ]

    if not errors:
        print("None")

    for result in errors:
        print(
            f"{result['case_id']} | "
            f"{result['domain']} | "
            f"{result['category']}"
        )


def main():
    benchmark = load_benchmark()

    assert MERGER_VERSION == "2.1.0-experimental"

    sources = {
        "lecture_merger.py": fingerprint(
            ROOT / "lecture_merger.py"
        ),
        "lecture_merger_experimental.py": fingerprint(
            ROOT / "lecture_merger_experimental.py"
        ),
        "evaluation/evaluate_concept_mergers.py": (
            fingerprint(Path(__file__))
        ),
    }

    reports = {
        name: evaluate_algorithm(benchmark, merger)
        for name, merger in ALGORITHMS.items()
    }

    for name, report in reports.items():
        print_algorithm_results(name, report)

    baseline = reports["v1_baseline"]["overall"]

    candidate = reports[
        "v2_1_conservative"
    ]["overall"]

    comparison = {
        "false_removals_prevented": (
            baseline["false_positives"]
            - candidate["false_positives"]
        ),
        "knowledge_preservation_change_pp": (
            candidate["knowledge_preservation"]
            - baseline["knowledge_preservation"]
        ) * 100,
        "precision_change_pp": (
            candidate["precision"]
            - baseline["precision"]
        ) * 100,
        "recall_change_pp": (
            candidate["recall"]
            - baseline["recall"]
        ) * 100,
        "f1_change_pp": (
            candidate["f1"]
            - baseline["f1"]
        ) * 100,
    }

    acceptance = {
        "all_distinct_knowledge_preserved": (
            candidate["false_positives"] == 0
        ),
        "exact_duplicates_removed": (
            reports["v2_1_conservative"]
            ["by_category"]["exact_duplicate"]
            ["true_positives"] == 6
        ),
        "whitespace_duplicates_removed": (
            reports["v2_1_conservative"]
            ["by_category"]["whitespace_variation"]
            ["true_positives"] == 6
        ),
        "false_removals_reduced": (
            candidate["false_positives"]
            < baseline["false_positives"]
        ),
        "benchmark_integrity_verified": (
            fingerprint(BENCHMARK)
            == EXPECTED_SHA256
        ),
    }

    report = {
        "evaluation_version": "1.0.0",
        "benchmark_version": "1.0.0",
        "benchmark_sha256": EXPECTED_SHA256,
        "benchmark_case_count": 48,
        "algorithm_case_evaluations": 96,
        "label_source": benchmark["label_source"],
        "merge_window_seconds": 300,
        "implementation_sha256": sources,
        "algorithms": reports,
        "comparison": comparison,
        "acceptance_checks": acceptance,
        "all_acceptance_checks_passed": all(
            acceptance.values()
        ),
        "external_ai_requests": 0,
    }

    print("\n" + "=" * 65)
    print("COMPARATIVE RESULTS")
    print("=" * 65)

    for field, value in comparison.items():
        if field.endswith("_pp"):
            print(f"{field}: {value:+.2f}")
        else:
            print(f"{field}: {value}")

    print("\nACCEPTANCE CHECKS")

    for name, passed in acceptance.items():
        status = "PASS" if passed else "FAIL"
        print(f"[{status}] {name}")

    content = (
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
            sort_keys=True,
        ) + "\n"
    ).encode("utf-8")

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if OUTPUT.exists():
        assert OUTPUT.read_bytes() == content, (
            "Existing evaluation report differs. "
            "Do not overwrite historical evidence."
        )
    else:
        with OUTPUT.open("xb") as file:
            file.write(content)

    print("\nBenchmark fingerprint: VERIFIED")
    print("Benchmark cases: 48")
    print("Algorithm-case evaluations: 96")
    print("Gemini API requests: 0")
    print("Report:", OUTPUT)
    print("Report SHA-256:", fingerprint(OUTPUT))

    if all(acceptance.values()):
        print("\nALL ACCEPTANCE CHECKS PASSED")
    else:
        raise SystemExit(
            "\nCANDIDATE ACCEPTANCE CHECKS FAILED"
        )


if __name__ == "__main__":
    main()
