
import json
import hashlib
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np


BACKEND_DIR = Path(__file__).resolve().parents[1]

PROJECT_DIR = BACKEND_DIR.parent

REPORT_PATH = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "noise_robustness"
    / "noise_robustness_report.json"
)

FIGURE_DIR = (
    PROJECT_DIR
    / "docs"
    / "figures"
    / "noise_robustness"
)

MARKDOWN_PATH = (
    PROJECT_DIR
    / "docs"
    / "noise_robustness_evaluation.md"
)

BASELINE = "v1_baseline"

CANDIDATE = "v3_timestamp_hidden"

NOISE_LEVELS = (
    "clean",
    "light",
    "moderate",
    "heavy",
)

BASELINE_COLOUR = "#64748B"
CANDIDATE_COLOUR = "#0F766E"
ERROR_COLOUR = "#C2413B"
FRAGMENTATION_COLOUR = "#D97706"
THRESHOLD_COLOUR = "#94A3B8"
TEXT_COLOUR = "#1E293B"

GENERATED_FIGURES = []


def hash_file(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def load_report():

    if not REPORT_PATH.is_file():

        raise FileNotFoundError(REPORT_PATH)

    report = json.loads(
        REPORT_PATH.read_text(encoding="utf-8")
    )

    assert report["successful_experiments"] == 60

    assert report["concept_instances"] == 560

    assert report["evaluated_pairs"] == 2340

    assert len(
        report["nonperfect_experiments"]
    ) == 5

    assert report["production_configuration_selected"] is False

    return report


def configure_style():

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 11,
        "axes.titlesize": 16,
        "axes.titleweight": "bold",
        "axes.labelsize": 11,
        "axes.labelcolor": TEXT_COLOUR,
        "text.color": TEXT_COLOUR,
        "xtick.color": TEXT_COLOUR,
        "ytick.color": TEXT_COLOUR,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": "#CBD5E1",
        "axes.grid": True,
        "grid.color": "#E2E8F0",
        "grid.alpha": 0.7,
        "axes.axisbelow": True,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "legend.frameon": False,
        "savefig.dpi": 300,
        "savefig.facecolor": "white",
    })


def save_figure(fig, filename):

    FIGURE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    path = FIGURE_DIR / filename

    fig.savefig(
        path,
        dpi=300,
        bbox_inches="tight",
        pad_inches=0.25,
    )

    plt.close(fig)

    assert path.is_file()

    assert path.stat().st_size > 0

    GENERATED_FIGURES.append(path)

    print(
        f"[PASS] {filename} | "
        f"{path.stat().st_size:,} bytes"
    )


def plot_noise_sensitivity(report):

    results = report["noise_level_results"]

    thresholds = report["acceptance_criteria"][
        "minimum_candidate_mean_f1_by_noise_level"
    ]

    baseline_scores = [
        results[level][BASELINE]["mean_f1"] * 100
        for level in NOISE_LEVELS
    ]

    candidate_scores = [
        results[level][CANDIDATE]["mean_f1"] * 100
        for level in NOISE_LEVELS
    ]

    minimum_scores = [
        thresholds[level] * 100
        for level in NOISE_LEVELS
    ]

    labels = [
        "Clean\n0%",
        "Light\n10%",
        "Moderate\n20%",
        "Heavy\n35%",
    ]

    x = np.arange(len(labels))

    fig, ax = plt.subplots(
        figsize=(10, 5.8)
    )

    ax.plot(
        x,
        baseline_scores,
        marker="o",
        linewidth=2.5,
        markersize=8,
        color=BASELINE_COLOUR,
        label="V1 baseline",
    )

    ax.plot(
        x,
        candidate_scores,
        marker="s",
        linewidth=2.5,
        markersize=8,
        color=CANDIDATE_COLOUR,
        label="V3 candidate",
    )

    ax.plot(
        x,
        minimum_scores,
        linestyle="--",
        marker=".",
        linewidth=1.8,
        color=THRESHOLD_COLOUR,
        label="Frozen V3 threshold",
    )

    for position, score in enumerate(
        candidate_scores
    ):

        ax.annotate(
            f"{score:.2f}%",
            (position, score),
            xytext=(0, 12),
            textcoords="offset points",
            ha="center",
            fontsize=10,
            fontweight="bold",
            color=CANDIDATE_COLOUR,
        )

    for position, score in enumerate(
        baseline_scores
    ):

        if abs(
            score - candidate_scores[position]
        ) < 0.001:

            continue

        ax.annotate(
            f"{score:.2f}%",
            (position, score),
            xytext=(0, -18),
            textcoords="offset points",
            ha="center",
            fontsize=10,
            color=BASELINE_COLOUR,
        )

    ax.set_title(
        "Topic Grouping Robustness Under Explanation Noise",
        loc="left",
        pad=18,
    )

    ax.set_ylabel("Mean pairwise F1 (%)")

    ax.set_xlabel("Target explanation noise rate")

    ax.set_xticks(x, labels)

    ax.set_ylim(75, 105)

    ax.set_xlim(-0.25, 3.25)

    ax.legend(loc="lower left")

    fig.text(
        0.12,
        0.01,
        "30 matched datasets | 60 experiments | "
        "Synthetic Hebrew explanation corruption",
        fontsize=9,
        color=BASELINE_COLOUR,
    )

    fig.tight_layout(
        rect=(0, 0.04, 1, 1)
    )

    save_figure(
        fig,
        "noise_sensitivity.png",
    )


def plot_error_distribution(report):

    results = report["configurations"]

    false_positives = [
        results[BASELINE]["false_positive"],
        results[CANDIDATE]["false_positive"],
    ]

    false_negatives = [
        results[BASELINE]["false_negative"],
        results[CANDIDATE]["false_negative"],
    ]

    fig, ax = plt.subplots(
        figsize=(8, 5.5)
    )

    x = np.arange(2)

    width = 0.32

    fp_bars = ax.bar(
        x - width / 2,
        false_positives,
        width,
        color=ERROR_COLOUR,
        label="Incorrect merging (FP)",
    )

    fn_bars = ax.bar(
        x + width / 2,
        false_negatives,
        width,
        color=FRAGMENTATION_COLOUR,
        label="Incorrect separation (FN)",
    )

    ax.bar_label(
        fp_bars,
        padding=4,
        fontweight="bold",
    )

    ax.bar_label(
        fn_bars,
        padding=4,
        fontweight="bold",
    )

    ax.set_title(
        "Pairwise Grouping Error Distribution",
        loc="left",
        pad=18,
    )

    ax.set_ylabel(
        "Incorrect concept-pair relationships"
    )

    ax.set_xticks(
        x,
        ["V1 baseline", "V3 candidate"],
    )

    maximum = max(
        false_positives + false_negatives
    )

    ax.set_ylim(
        0,
        max(1, maximum * 1.35),
    )

    ax.legend(loc="upper right")

    ax.grid(axis="x", visible=False)

    fig.tight_layout()

    save_figure(
        fig,
        "noise_error_distribution.png",
    )


def plot_subject_performance(report):

    results = report["subject_results"]

    subjects = sorted(results)

    baseline_scores = [
        results[subject][BASELINE]["mean_f1"] * 100
        for subject in subjects
    ]

    candidate_scores = [
        results[subject][CANDIDATE]["mean_f1"] * 100
        for subject in subjects
    ]

    fig, ax = plt.subplots(
        figsize=(10, 5.5)
    )

    x = np.arange(len(subjects))

    width = 0.32

    baseline_bars = ax.bar(
        x - width / 2,
        baseline_scores,
        width,
        color=BASELINE_COLOUR,
        label="V1 baseline",
    )

    candidate_bars = ax.bar(
        x + width / 2,
        candidate_scores,
        width,
        color=CANDIDATE_COLOUR,
        label="V3 candidate",
    )

    ax.bar_label(
        baseline_bars,
        fmt="%.2f%%",
        padding=4,
        fontsize=10,
    )

    ax.bar_label(
        candidate_bars,
        fmt="%.2f%%",
        padding=4,
        fontsize=10,
    )

    ax.set_title(
        "Noise Robustness Across Academic Subjects",
        loc="left",
        pad=18,
    )

    ax.set_ylabel("Mean pairwise F1 (%)")

    ax.set_xticks(x, subjects)

    ax.set_ylim(0, 115)

    ax.legend(
        loc="lower center",
        ncol=2,
    )

    ax.grid(axis="x", visible=False)

    fig.tight_layout()

    save_figure(
        fig,
        "noise_subject_performance.png",
    )


def plot_paired_comparison(report):

    paired = report["paired_comparison"]

    values = [
        paired["candidate_wins"],
        paired["baseline_wins"],
        paired["ties"],
    ]

    labels = [
        "V3 wins",
        "V1 wins",
        "Ties",
    ]

    colours = [
        CANDIDATE_COLOUR,
        FRAGMENTATION_COLOUR,
        THRESHOLD_COLOUR,
    ]

    total = paired["paired_datasets"]

    assert sum(values) == total

    fig, ax = plt.subplots(
        figsize=(8, 5.5)
    )

    wedges, _ = ax.pie(
        values,
        colors=colours,
        startangle=90,
        counterclock=False,
        wedgeprops={
            "width": 0.35,
            "edgecolor": "white",
            "linewidth": 2,
        },
    )

    ax.text(
        0,
        0.08,
        str(total),
        ha="center",
        va="center",
        fontsize=30,
        fontweight="bold",
    )

    ax.text(
        0,
        -0.16,
        "Matched datasets",
        ha="center",
        va="center",
        fontsize=10,
    )

    legend_labels = [
        f"{label}: {value} "
        f"({value / total:.1%})"
        for label, value in zip(
            labels,
            values,
        )
    ]

    ax.legend(
        wedges,
        legend_labels,
        loc="center left",
        bbox_to_anchor=(1.0, 0.5),
    )

    ax.set_title(
        "Paired Configuration Outcomes",
        loc="left",
        pad=18,
    )

    fig.tight_layout()

    save_figure(
        fig,
        "noise_paired_comparison.png",
    )


def update_markdown():

    start_marker = "<!-- NOISE_FIGURES_START -->"

    end_marker = "<!-- NOISE_FIGURES_END -->"

    original = MARKDOWN_PATH.read_text(
        encoding="utf-8"
    )

    section = "\n".join([
        start_marker,
        "",
        "## Evaluation figures",
        "",
        "### Noise sensitivity",
        "",
        "![Noise sensitivity]"
        "(figures/noise_robustness/noise_sensitivity.png)",
        "",
        "### Pairwise error distribution",
        "",
        "![Error distribution]"
        "(figures/noise_robustness/noise_error_distribution.png)",
        "",
        "### Subject-level performance",
        "",
        "![Subject performance]"
        "(figures/noise_robustness/noise_subject_performance.png)",
        "",
        "### Paired configuration outcomes",
        "",
        "![Paired outcomes]"
        "(figures/noise_robustness/noise_paired_comparison.png)",
        "",
        end_marker,
    ])

    if start_marker in original:

        assert original.count(start_marker) == 1

        assert original.count(end_marker) == 1

        start = original.index(start_marker)

        end = (
            original.index(end_marker)
            + len(end_marker)
        )

        updated = (
            original[:start]
            + section
            + original[end:]
        )

    else:

        assert end_marker not in original

        anchor = "\n## Limitations\n"

        assert original.count(anchor) == 1

        updated = original.replace(
            anchor,
            "\n" + section + "\n" + anchor,
            1,
        )

    temporary = MARKDOWN_PATH.with_suffix(
        ".md.tmp"
    )

    temporary.write_text(
        updated,
        encoding="utf-8",
    )

    temporary.replace(MARKDOWN_PATH)

    print("[PASS] Markdown figure references")


def main():

    if not __debug__:

        raise RuntimeError(
            "Run without Python optimisation."
        )

    print("NOISE ROBUSTNESS VISUALISATIONS")
    print("=" * 60)

    original_report_hash = hash_file(
        REPORT_PATH
    )

    report = load_report()

    configure_style()

    GENERATED_FIGURES.clear()

    plot_noise_sensitivity(report)

    plot_error_distribution(report)

    plot_subject_performance(report)

    plot_paired_comparison(report)

    assert len(GENERATED_FIGURES) == 4

    update_markdown()

    assert hash_file(REPORT_PATH) == (
        original_report_hash
    )

    print("\nFINAL VISUALISATION VALIDATION")
    print("=" * 60)

    print(
        "Matplotlib version:",
        matplotlib.__version__,
    )

    print("Figures generated:", len(GENERATED_FIGURES))

    print("Image resolution: 300 DPI")

    print("Markdown references: PASS")

    print("Original JSON report unchanged: PASS")

    print("Frozen files modified: 0")

    print("API requests: 0")

    print("\nFigure directory:")
    print(FIGURE_DIR)

    print("\nNoise robustness visualisations generated.")


if __name__ == "__main__":

    main()
