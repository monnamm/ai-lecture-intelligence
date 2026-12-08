
import argparse
import json

from pathlib import Path
from statistics import mean


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent

REPRODUCIBILITY_DIR = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "reproducibility"
)

DOCS_DIR = PROJECT_DIR / "docs"


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def safe_divide(numerator, denominator):
    if denominator == 0:
        return None

    return numerator / denominator


def percentage(value):
    if value is None:
        return "Undefined"

    return f"{value:.2%}"


def aggregate_results(session):
    runs = [
        run
        for dataset in session["datasets"]
        for run in dataset["runs"]
    ]

    successful = [
        run for run in runs
        if run["status"] == "success"
    ]

    f1_scores = [
        run["metrics"]["pairwise_f1"]
        for run in successful
        if run["metrics"]["pairwise_f1"] is not None
    ]

    tp = sum(
        run["metrics"]["true_positive"]
        for run in successful
    )

    fp = sum(
        run["metrics"]["false_positive"]
        for run in successful
    )

    fn = sum(
        run["metrics"]["false_negative"]
        for run in successful
    )

    tn = sum(
        run["metrics"]["true_negative"]
        for run in successful
    )

    exact_matches = sum(
        run["metrics"]["identical_partition"]
        for run in successful
    )

    concept_instances = sum(
        run["metrics"]["total_concepts"]
        for run in successful
    )

    total_pairs = tp + fp + fn + tn

    latencies = [
        run["processing_time_seconds"]
        for run in successful
    ]

    comparisons = 0
    weighted_agreement = 0.0

    for dataset in session["datasets"]:
        stats = dataset["statistics"]

        count = stats["inter_run_comparisons"]
        agreement = stats["mean_inter_run_rand_index"]

        if agreement is not None:
            comparisons += count
            weighted_agreement += count * agreement

    return {
        "dataset_count": session["dataset_count"],
        "attempted_runs": len(runs),
        "successful_runs": len(successful),
        "failed_runs": len(runs) - len(successful),
        "run_failure_rate": safe_divide(
            len(runs) - len(successful),
            len(runs),
        ),
        "exact_partition_matches": exact_matches,
        "exact_partition_rate": safe_divide(
            exact_matches,
            len(runs),
        ),
        "distinct_benchmark_concepts": sum(
            dataset["concept_count"]
            for dataset in session["datasets"]
        ),
        "evaluated_concept_instances": concept_instances,
        "evaluated_concept_pairs": total_pairs,
        "true_positive": tp,
        "false_positive": fp,
        "false_negative": fn,
        "true_negative": tn,
        "mean_run_f1": (
            mean(f1_scores)
            if f1_scores else None
        ),
        "micro_precision": safe_divide(tp, tp + fp),
        "micro_recall": safe_divide(tp, tp + fn),
        "micro_f1": safe_divide(
            2 * tp,
            2 * tp + fp + fn,
        ),
        "pooled_rand_index": safe_divide(
            tp + tn,
            total_pairs,
        ),
        "mean_concept_retention": (
            mean(
                run["integrity"]["concept_retention"]
                for run in successful
            )
            if successful else None
        ),
        "mean_latency_seconds": (
            round(mean(latencies), 3)
            if latencies else None
        ),
        "min_latency_seconds": (
            min(latencies)
            if latencies else None
        ),
        "max_latency_seconds": (
            max(latencies)
            if latencies else None
        ),
        "inter_run_comparisons": comparisons,
        "mean_inter_run_rand_index": safe_divide(
            weighted_agreement,
            comparisons,
        ),
    }


def analyse_disagreements(session):
    disagreements = []

    for dataset in session["datasets"]:
        for run in dataset["runs"]:

            if run["status"] != "success":
                continue

            metrics = run["metrics"]

            if metrics["identical_partition"]:
                continue

            if (
                metrics["false_positive"] == 0
                and metrics["false_negative"] > 0
            ):
                disagreement_type = "over_segmentation"

            elif (
                metrics["false_negative"] == 0
                and metrics["false_positive"] > 0
            ):
                disagreement_type = "under_segmentation"

            else:
                disagreement_type = "mixed_disagreement"

            disagreements.append({
                "subject": dataset["subject"],
                "run_number": run["run_number"],
                "disagreement_type": disagreement_type,
                "metrics": metrics,
                "predicted_sections": [
                    {
                        "title": section["title"],
                        "concept_ids": [
                            concept["concept_id"]
                            for concept in section["concepts"]
                        ],
                    }
                    for section in run["prediction"]["sections"]
                ],
            })

    return disagreements


def build_markdown(report):
    aggregate = report["aggregate"]

    lines = [
        "# AI Lecture Intelligence",
        "",
        "## Topic Grouping Reproducibility Evaluation",
        "",
        "### Experimental objective",
        "",
        "Evaluate the consistency of AI-generated topic "
        "partitions across repeated requests using fixed "
        "benchmark inputs.",
        "",
        f"**Model:** `{report['model']}`",
        "",
        f"**Session:** `{report['session_id']}`",
        "",
        "### Experimental methodology",
        "",
        "- Four academic datasets.",
        "- Five repeated requests per dataset.",
        "- Identical inputs within each dataset.",
        "- Fixed topic discovery implementation.",
        "- Pairwise reference agreement and inter-run agreement.",
        "- Structural validation and concept integrity checks.",
        "- Individual experiment results preserved.",
        "",
        "### Results by academic subject",
        "",
        "| Subject | Successful runs | Mean F1 | "
        "Exact partition rate | Inter-run Rand index | "
        "Mean latency |",
        "|---|---:|---:|---:|---:|---:|",
    ]

    for dataset in report["datasets"]:
        stats = dataset["statistics"]

        lines.append(
            f"| {dataset['subject']} "
            f"| {stats['successful_runs']}/"
            f"{stats['attempted_runs']} "
            f"| {percentage(stats['mean_f1'])} "
            f"| {percentage(stats['exact_partition_rate_all_attempts'])} "
            f"| {percentage(stats['mean_inter_run_rand_index'])} "
            f"| {stats['mean_successful_latency_seconds']} s |"
        )

    lines.extend([
        "",
        "### Aggregate results",
        "",
        "| Metric | Result |",
        "|---|---:|",
        f"| Attempted runs | {aggregate['attempted_runs']} |",
        f"| Successful runs | {aggregate['successful_runs']} |",
        f"| Failed runs | {aggregate['failed_runs']} |",
        f"| Distinct benchmark concepts | "
        f"{aggregate['distinct_benchmark_concepts']} |",
        f"| Evaluated concept instances | "
        f"{aggregate['evaluated_concept_instances']} |",
        f"| Evaluated concept pairs | "
        f"{aggregate['evaluated_concept_pairs']} |",
        f"| Mean run F1 | "
        f"{percentage(aggregate['mean_run_f1'])} |",
        f"| Micro precision | "
        f"{percentage(aggregate['micro_precision'])} |",
        f"| Micro recall | "
        f"{percentage(aggregate['micro_recall'])} |",
        f"| Micro F1 | "
        f"{percentage(aggregate['micro_f1'])} |",
        f"| Pooled Rand index | "
        f"{percentage(aggregate['pooled_rand_index'])} |",
        f"| Exact partition rate | "
        f"{percentage(aggregate['exact_partition_rate'])} |",
        f"| Mean concept retention | "
        f"{percentage(aggregate['mean_concept_retention'])} |",
        f"| Mean inter-run Rand index | "
        f"{percentage(aggregate['mean_inter_run_rand_index'])} |",
        f"| Mean processing latency | "
        f"{aggregate['mean_latency_seconds']} s |",
        "",
        "### Disagreement analysis",
        "",
    ])

    if not report["disagreements"]:
        lines.append(
            "No reference partition disagreements were observed."
        )

    for item in report["disagreements"]:
        metrics = item["metrics"]

        lines.extend([
            f"#### {item['subject']} — Run {item['run_number']}",
            "",
            f"- Disagreement type: `{item['disagreement_type']}`",
            f"- Pairwise F1: {percentage(metrics['pairwise_f1'])}",
            f"- False positives: {metrics['false_positive']}",
            f"- False negatives: {metrics['false_negative']}",
            f"- Reference sections: {metrics['baseline_sections']}",
            f"- Predicted sections: {metrics['ai_sections']}",
            "",
        ])

    if report.get("review_notes"):
        lines.extend([
            "### Qualitative review",
            "",
            report["review_notes"],
            "",
        ])

    lines.extend([
        "### Limitations",
        "",
        "- The evaluation covers a small set of benchmark concepts.",
        "- Three datasets are synthetic.",
        "- The real lecture uses a keyword-based reference grouping.",
        "- Reference agreement does not establish academic correctness.",
        "- Alternative topic granularities may be academically valid.",
        "- Section title quality is not quantitatively evaluated.",
        "- Five repetitions per dataset provide preliminary evidence.",
        "- Processing latency excludes the rest of the lecture pipeline.",
        "",
        "### Conclusion",
        "",
        "The results provide preliminary evidence of topic grouping "
        "consistency on the evaluated datasets. Further testing with "
        "noisy, ambiguous and unseen lecture content is required.",
        "",
    ])

    return "\n".join(lines)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--session",
        required=True,
    )

    args = parser.parse_args()

    session_dir = (
        REPRODUCIBILITY_DIR / args.session
    )

    session = load_json(
        session_dir / "session_summary.json"
    )

    aggregate = aggregate_results(session)

    disagreements = analyse_disagreements(session)

    report = {
        "report_version": "1.0",
        "evaluation_type": "topic_grouping_reproducibility",
        "session_id": session["session_id"],
        "model": session["model"],
        "aggregate": aggregate,
        "disagreements": disagreements,
        "datasets": [
            {
                "subject": dataset["subject"],
                "dataset_key": dataset["dataset_key"],
                "dataset_type": dataset["dataset_type"],
                "reference_type": dataset["reference_type"],
                "statistics": dataset["statistics"],
            }
            for dataset in session["datasets"]
        ],
    }

    # Qualitative review applies only to the
    # specific experiment that was inspected.

    if session["session_id"] == "20261130T201447Z_74095ac1":
        report["review_notes"] = (
            "Psychology Run 1 separated cognitive dissonance "
            "(C010) into a standalone section concerning attitudes "
            "and psychological conflict. This produced two false "
            "negative concept pairs and no false positives. "
            "All concepts were preserved. The alternative grouping "
            "is academically defensible, although more granular "
            "than the authored reference. No prompt modification "
            "was made in response to this disagreement."
        )

    json_path = (
        session_dir / "reproducibility_report.json"
    )

    DOCS_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    markdown_path = (
        DOCS_DIR
        / f"topic_grouping_reproducibility_{args.session}.md"
    )

    json_path.write_text(
        json.dumps(
            report,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    markdown_path.write_text(
        build_markdown(report),
        encoding="utf-8",
    )

    print("REPRODUCIBILITY EVALUATION REPORT")
    print("=" * 60)

    for key, value in aggregate.items():
        print(f"{key}: {value}")

    print("\nDisagreements:", len(disagreements))

    print("\nJSON report:")
    print(json_path)

    print("\nMarkdown report:")
    print(markdown_path)

    print("\nReproducibility report generated.")


if __name__ == "__main__":
    main()
