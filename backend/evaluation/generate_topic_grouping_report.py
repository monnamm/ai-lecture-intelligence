
import json

from pathlib import Path
from statistics import mean


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent

REAL_LECTURE_DIR = (
    BACKEND_DIR / "data" / "real_lectures"
)

EVALUATION_DIR = (
    BACKEND_DIR / "data" / "evaluation_results"
)

DOCS_DIR = PROJECT_DIR / "docs"

JSON_OUTPUT = (
    EVALUATION_DIR
    / "consolidated_topic_grouping_report.json"
)

MARKDOWN_OUTPUT = (
    DOCS_DIR
    / "topic_grouping_evaluation.md"
)


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def safe_divide(numerator, denominator):
    if denominator == 0:
        return None

    return numerator / denominator


def format_percentage(value):
    if value is None:
        return "Undefined"

    return f"{value:.2%}"


def load_automata_result():
    metrics = load_json(
        REAL_LECTURE_DIR
        / "topic_grouping_evaluation_30min_v2.json"
    )

    prediction = load_json(
        REAL_LECTURE_DIR
        / "ai_topic_grouped_summary_30min_v2.json"
    )

    evaluation = prediction["evaluation"]

    return {
        "dataset_name": "automata_real_lecture_30min_v2",
        "subject": "Automata Theory",
        "dataset_type": "real_lecture",
        "reference_type": "keyword_based_baseline",
        "model": prediction["model"],
        "concept_retention_percent": evaluation[
            "concept_retention_percent"
        ],
        "missing_concepts": evaluation[
            "missing_concepts"
        ],
        "duplicate_concepts": evaluation[
            "duplicate_concepts"
        ],
        "modified_concept_records": evaluation[
            "modified_concept_records"
        ],
        "processing_time_seconds": evaluation[
            "processing_time_seconds"
        ],
        "metrics": metrics,
    }


def load_cross_subject_result(filename):
    data = load_json(
        EVALUATION_DIR / filename
    )

    return {
        "dataset_name": data["dataset_name"],
        "subject": data["subject"],
        "dataset_type": data["dataset_type"],
        "reference_type": "authored_synthetic_reference",
        "model": data["model"],
        "concept_retention_percent": data[
            "concept_retention_percent"
        ],
        "missing_concepts": data[
            "missing_concepts"
        ],
        "duplicate_concepts": data[
            "duplicate_concepts"
        ],
        "modified_concept_records": data[
            "modified_concept_records"
        ],
        "processing_time_seconds": data[
            "processing_time_seconds"
        ],
        "metrics": data["metrics"],
    }


def aggregate_results(results):
    total_concepts = sum(
        item["metrics"]["total_concepts"]
        for item in results
    )

    total_pairs = sum(
        item["metrics"]["total_pairs"]
        for item in results
    )

    tp = sum(
        item["metrics"]["true_positive"]
        for item in results
    )

    fp = sum(
        item["metrics"]["false_positive"]
        for item in results
    )

    fn = sum(
        item["metrics"]["false_negative"]
        for item in results
    )

    tn = sum(
        item["metrics"]["true_negative"]
        for item in results
    )

    assert total_pairs == tp + fp + fn + tn

    missing = sum(
        item["missing_concepts"]
        for item in results
    )

    duplicates = sum(
        item["duplicate_concepts"]
        for item in results
    )

    modified = sum(
        item["modified_concept_records"]
        for item in results
    )

    latency = [
        item["processing_time_seconds"]
        for item in results
    ]

    f1_values = [
        item["metrics"]["pairwise_f1"]
        for item in results
        if item["metrics"]["pairwise_f1"]
        is not None
    ]

    retention = safe_divide(
        sum(
            item["metrics"]["total_concepts"]
            * item["concept_retention_percent"]
            / 100
            for item in results
        ),
        total_concepts,
    )

    return {
        "dataset_count": len(results),
        "subject_count": len({
            item["subject"]
            for item in results
        }),
        "total_concepts": total_concepts,
        "total_pairs": total_pairs,
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "true_negative": tn,
        "micro_precision": safe_divide(
            tp, tp + fp
        ),
        "micro_recall": safe_divide(
            tp, tp + fn
        ),
        "micro_f1": safe_divide(
            2 * tp,
            2 * tp + fp + fn,
        ),
        "macro_f1": (
            mean(f1_values)
            if f1_values
            else None
        ),
        "pooled_rand_index": safe_divide(
            tp + tn,
            total_pairs,
        ),
        "concept_retention": retention,
        "missing_concepts": missing,
        "duplicate_concepts": duplicates,
        "modified_concept_records": modified,
        "mean_latency_seconds": round(
            mean(latency), 3
        ),
        "min_latency_seconds": min(latency),
        "max_latency_seconds": max(latency),
        "identical_partitions": sum(
            item["metrics"]["identical_partition"]
            for item in results
        ),
    }


def build_markdown_report(report):
    aggregate = report["aggregate"]
    results = report["experiments"]

    lines = [
        "# AI Lecture Intelligence",
        "",
        "## Topic Grouping Evaluation",
        "",
        "### Objective",
        "",
        "Evaluate whether an LLM can organise lecture "
        "concepts into coherent academic topics across "
        "multiple subjects while preserving original "
        "concept records and timestamps.",
        "",
        "### Methodology",
        "",
        "The system assigns unique concept IDs, "
        "constructs a subject-independent prompt, "
        "requests topic assignments from Gemini, "
        "validates the response, and reconstructs "
        "the original concept records.",
        "",
        "Reference assignments are excluded "
        "from the AI input.",
        "",
        "### Experimental Results",
        "",
        "| Subject | Dataset type | Concepts | "
        "Pairs | Precision | Recall | F1 | "
        "Rand index | Latency |",
        "|---|---|---:|---:|---:|---:|"
        "---:|---:|---:|",
    ]

    for item in results:
        metrics = item["metrics"]

        lines.append(
            f"| {item['subject']} "
            f"| {item['dataset_type']} "
            f"| {metrics['total_concepts']} "
            f"| {metrics['total_pairs']} "
            f"| {format_percentage(metrics['pairwise_precision'])} "
            f"| {format_percentage(metrics['pairwise_recall'])} "
            f"| {format_percentage(metrics['pairwise_f1'])} "
            f"| {format_percentage(metrics['rand_index'])} "
            f"| {item['processing_time_seconds']:.2f} s |"
        )

    lines.extend([
        "",
        "### Aggregate Results",
        "",
        "| Metric | Result |",
        "|---|---:|",
        f"| Academic subjects | {aggregate['subject_count']} |",
        f"| Evaluated concepts | {aggregate['total_concepts']} |",
        f"| Evaluated concept pairs | {aggregate['total_pairs']} |",
        f"| Micro precision | {format_percentage(aggregate['micro_precision'])} |",
        f"| Micro recall | {format_percentage(aggregate['micro_recall'])} |",
        f"| Micro F1 | {format_percentage(aggregate['micro_f1'])} |",
        f"| Macro F1 | {format_percentage(aggregate['macro_f1'])} |",
        f"| Pooled Rand index | {format_percentage(aggregate['pooled_rand_index'])} |",
        f"| Concept retention | {format_percentage(aggregate['concept_retention'])} |",
        f"| Missing concepts | {aggregate['missing_concepts']} |",
        f"| Duplicate concepts | {aggregate['duplicate_concepts']} |",
        f"| Modified records | {aggregate['modified_concept_records']} |",
        f"| Mean latency | {aggregate['mean_latency_seconds']:.3f} s |",
        "",
        "### Reference Groupings",
        "",
        "The automata experiment uses a deterministic "
        "keyword-based baseline on a real lecture.",
        "",
        "The machine learning, operating systems, "
        "and psychology experiments use authored "
        "synthetic reference partitions.",
        "",
        "### Limitations",
        "",
        "- Small evaluation dataset.",
        "- Only one real lecture evaluated.",
        "- Synthetic references are not independently annotated.",
        "- Alternative academically valid partitions may exist.",
        "- Section-title quality is not quantitatively evaluated.",
        "- Single recorded run per dataset.",
        "- Latency excludes transcript extraction and summarisation.",
        "- Reference agreement is not equivalent to academic accuracy.",
        "",
        "### Conclusion",
        "",
        "The recorded experiments provide preliminary "
        "evidence that subject-independent LLM-based "
        "topic discovery can reproduce the selected "
        "reference partitions while preserving "
        "original lecture concept records.",
        "",
        "Further real-lecture evaluation, independent "
        "annotation and repeated robustness experiments "
        "are required before making broader "
        "generalisation claims.",
        "",
    ])

    return "\n".join(lines)


def main():
    results = [
        load_automata_result(),
        load_cross_subject_result(
            "machine_learning_topic_grouping_v1_results.json"
        ),
        load_cross_subject_result(
            "operating_systems_topic_grouping_v1_results.json"
        ),
        load_cross_subject_result(
            "psychology_topic_grouping_v1_results.json"
        ),
    ]

    aggregate = aggregate_results(results)

    report = {
        "report_version": "1.0",
        "evaluation_type": "topic_grouping",
        "models": sorted({
            item["model"]
            for item in results
        }),
        "aggregate": aggregate,
        "experiments": results,
    }

    EVALUATION_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    DOCS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    JSON_OUTPUT.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    MARKDOWN_OUTPUT.write_text(
        build_markdown_report(report),
        encoding="utf-8",
    )

    print("CONSOLIDATED TOPIC GROUPING REPORT")
    print("=" * 60)

    for key, value in aggregate.items():
        if key in {
            "micro_precision",
            "micro_recall",
            "micro_f1",
            "macro_f1",
            "pooled_rand_index",
            "concept_retention",
        }:
            value = format_percentage(value)

        print(f"{key}: {value}")

    print("\nJSON report:")
    print(JSON_OUTPUT)

    print("\nMarkdown report:")
    print(MARKDOWN_OUTPUT)

    print("\nConsolidated report generated.")


if __name__ == "__main__":
    main()
