
import hashlib
import json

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
    / "ambiguity_robustness"
    / "ambiguity_robustness_report.json"
)

DOC_PATH = (
    PROJECT_DIR
    / "docs"
    / "ambiguity_robustness_evaluation.md"
)

FIGURE_DIR = (
    PROJECT_DIR
    / "docs"
    / "figures"
    / "ambiguity_robustness"
)

EXPECTED_REPORT_SHA256 = (
    "97fa4045819bd21728aa3c5ce995d27e1"
    "df4095fd5a75fc4306b434c0cfbcdbb"
)

BASELINE = "v1_baseline"
CANDIDATE = "v3_timestamp_hidden"

BLUE = "#52749B"
GREEN = "#27866C"
ORANGE = "#D58B52"
GREY = "#A8B3C1"
DARK = "#253247"

FIGURE_START = "<!-- AMBIGUITY_FIGURES_START -->"
FIGURE_END = "<!-- AMBIGUITY_FIGURES_END -->"


def hash_file(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def load_report():

    fingerprint = hash_file(REPORT_PATH)

    if fingerprint != EXPECTED_REPORT_SHA256:

        raise ValueError(
            "Ambiguity report fingerprint mismatch."
        )

    with REPORT_PATH.open(
        "r",
        encoding="utf-8",
    ) as file:

        return json.load(file)


def configure_style():

    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 11,
        "axes.titlesize": 16,
        "axes.titleweight": "bold",
        "axes.labelsize": 11,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": GREY,
        "axes.labelcolor": DARK,
        "text.color": DARK,
        "xtick.color": DARK,
        "ytick.color": DARK,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "legend.frameon": False,
        "savefig.facecolor": "white",
    })


def save_figure(fig, filename):

    path = FIGURE_DIR / filename

    fig.savefig(
        path,
        dpi=300,
        bbox_inches="tight",
        pad_inches=0.25,
    )

    plt.close(fig)

    if not path.exists() or path.stat().st_size == 0:

        raise ValueError(
            f"Figure generation failed: {filename}"
        )

    print(f"[CREATED] {filename}")

    return path


def add_percentage_labels(ax, bars):

    for bar in bars:

        height = bar.get_height()

        ax.annotate(
            f"{height:.2f}%",
            (
                bar.get_x() + bar.get_width() / 2,
                height,
            ),
            xytext=(0, 5),
            textcoords="offset points",
            ha="center",
            va="bottom",
            fontsize=10,
        )


def style_percentage_axis(ax):

    ax.set_ylim(0, 115)

    ax.set_yticks(
        np.arange(0, 101, 20)
    )

    ax.set_ylabel("F1 score (%)")

    ax.grid(
        axis="y",
        alpha=0.2,
    )

    ax.set_axisbelow(True)


def plot_strict_vs_best(report):

    configs = report["configurations"]

    strict = [
        configs[key]["mean_strict_f1"] * 100
        for key in (BASELINE, CANDIDATE)
    ]

    best = [
        configs[key]["mean_best_f1"] * 100
        for key in (BASELINE, CANDIDATE)
    ]

    x = np.arange(2)
    width = 0.32

    fig, ax = plt.subplots(
        figsize=(8, 5.2)
    )

    first = ax.bar(
        x - width / 2,
        strict,
        width,
        color=BLUE,
        label="Strict F1",
    )

    second = ax.bar(
        x + width / 2,
        best,
        width,
        color=GREEN,
        label="Best-reference F1",
    )

    add_percentage_labels(ax, first)
    add_percentage_labels(ax, second)

    ax.set_xticks(
        x,
        ["V1 baseline", "V3 candidate"],
    )

    style_percentage_axis(ax)

    ax.set_title(
        "Strict vs Ambiguity-Aware Evaluation",
        pad=20,
    )

    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.12),
        ncol=2,
    )

    fig.text(
        0.5,
        0.01,
        "Three benchmarks, nine predictions per configuration.",
        ha="center",
        fontsize=9,
        color="#64748B",
    )

    fig.tight_layout(
        rect=(0, 0.06, 1, 1)
    )

    return save_figure(
        fig,
        "strict_vs_best_f1.png",
    )


def plot_reference_outcomes(report):

    configs = report["configurations"]

    fields = [
        (
            "primary_exact_matches",
            "Primary exact match",
            GREEN,
        ),
        (
            "alternative_exact_matches",
            "Alternative exact match",
            BLUE,
        ),
        (
            "no_exact_matches",
            "No exact match",
            ORANGE,
        ),
    ]

    fig, ax = plt.subplots(
        figsize=(9, 4.5)
    )

    y = np.arange(2)
    left = np.zeros(2)

    for field, label, colour in fields:

        values = np.array([
            configs[key][field]
            for key in (BASELINE, CANDIDATE)
        ])

        ax.barh(
            y,
            values,
            left=left,
            color=colour,
            height=0.48,
            label=label,
        )

        for index, value in enumerate(values):

            if value > 0:

                ax.text(
                    left[index] + value / 2,
                    y[index],
                    str(value),
                    ha="center",
                    va="center",
                    color="white",
                    fontweight="bold",
                    fontsize=13,
                )

        left += values

    ax.set_yticks(
        y,
        ["V1 baseline", "V3 candidate"],
    )

    ax.invert_yaxis()

    ax.set_xlim(0, 9)
    ax.set_xticks(range(10))

    ax.set_xlabel("Number of predictions")

    ax.set_title(
        "Frozen Reference Match Distribution",
        pad=20,
    )

    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.20),
        ncol=3,
        fontsize=9,
    )

    fig.tight_layout()

    return save_figure(
        fig,
        "reference_match_distribution.png",
    )


def plot_subject_performance(report):

    subjects = report["subject_results"]

    names = list(subjects)

    baseline = [
        subjects[name][BASELINE]["mean_best_f1"] * 100
        for name in names
    ]

    candidate = [
        subjects[name][CANDIDATE]["mean_best_f1"] * 100
        for name in names
    ]

    labels = [
        name.replace(" ", "\n", 1)
        for name in names
    ]

    x = np.arange(len(names))
    width = 0.32

    fig, ax = plt.subplots(
        figsize=(9, 5.5)
    )

    first = ax.bar(
        x - width / 2,
        baseline,
        width,
        color=BLUE,
        label="V1 baseline",
    )

    second = ax.bar(
        x + width / 2,
        candidate,
        width,
        color=GREEN,
        label="V3 candidate",
    )

    add_percentage_labels(ax, first)
    add_percentage_labels(ax, second)

    ax.set_xticks(x, labels)

    style_percentage_axis(ax)

    ax.set_ylabel(
        "Mean best-reference F1 (%)"
    )

    ax.set_title(
        "Semantic Ambiguity Across Academic Subjects",
        pad=20,
    )

    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.16),
        ncol=2,
    )

    fig.tight_layout()

    return save_figure(
        fig,
        "ambiguity_subject_performance.png",
    )


def plot_pairwise_errors(report):

    configs = report["configurations"]

    false_positives = [
        configs[key]["best_pair_metrics"]["false_positive"]
        for key in (BASELINE, CANDIDATE)
    ]

    false_negatives = [
        configs[key]["best_pair_metrics"]["false_negative"]
        for key in (BASELINE, CANDIDATE)
    ]

    x = np.arange(2)
    width = 0.32

    fig, ax = plt.subplots(
        figsize=(8, 5.2)
    )

    first = ax.bar(
        x - width / 2,
        false_positives,
        width,
        color=ORANGE,
        label="False positives",
    )

    second = ax.bar(
        x + width / 2,
        false_negatives,
        width,
        color=BLUE,
        label="False negatives",
    )

    for bars in (first, second):

        for bar in bars:

            height = bar.get_height()

            ax.annotate(
                str(int(height)),
                (
                    bar.get_x() + bar.get_width() / 2,
                    height,
                ),
                xytext=(0, 5),
                textcoords="offset points",
                ha="center",
                va="bottom",
                fontweight="bold",
            )

    maximum = max(
        false_positives + false_negatives
    )

    ax.set_ylim(
        0,
        max(5, maximum * 1.18),
    )

    ax.set_xticks(
        x,
        ["V1 baseline", "V3 candidate"],
    )

    ax.set_ylabel(
        "Pairwise disagreements"
    )

    ax.set_title(
        "Best-Reference Pairwise Error Distribution",
        pad=20,
    )

    ax.grid(
        axis="y",
        alpha=0.2,
    )

    ax.set_axisbelow(True)

    ax.legend(
        loc="upper center",
        bbox_to_anchor=(0.5, -0.12),
        ncol=2,
    )

    fig.tight_layout()

    return save_figure(
        fig,
        "ambiguity_pairwise_errors.png",
    )


def update_markdown():

    content = DOC_PATH.read_text(
        encoding="utf-8"
    )

    block = "\n".join([
        FIGURE_START,
        "",
        "## Evaluation visualisations",
        "",
        "### Strict versus best-reference F1",
        "",
        "![Strict versus best-reference F1]"
        "(figures/ambiguity_robustness/strict_vs_best_f1.png)",
        "",
        "### Reference match distribution",
        "",
        "![Reference match distribution]"
        "(figures/ambiguity_robustness/reference_match_distribution.png)",
        "",
        "### Subject-level performance",
        "",
        "![Subject-level performance]"
        "(figures/ambiguity_robustness/ambiguity_subject_performance.png)",
        "",
        "### Pairwise error distribution",
        "",
        "![Pairwise error distribution]"
        "(figures/ambiguity_robustness/ambiguity_pairwise_errors.png)",
        "",
        "All figures were generated offline from "
        "the verified ambiguity robustness report.",
        "",
        FIGURE_END,
        "",
    ])

    has_start = FIGURE_START in content
    has_end = FIGURE_END in content

    if has_start != has_end:

        raise ValueError(
            "Incomplete visualisation markers."
        )

    if has_start:

        if (
            content.count(FIGURE_START) != 1
            or content.count(FIGURE_END) != 1
        ):

            raise ValueError(
                "Duplicate visualisation markers."
            )

        start = content.index(FIGURE_START)

        end = content.index(
            FIGURE_END,
            start,
        ) + len(FIGURE_END)

        updated = (
            content[:start]
            + block
            + content[end:].lstrip("\n")
        )

    else:

        heading = "## Limitations"

        if heading not in content:

            raise ValueError(
                "Limitations heading not found."
            )

        updated = content.replace(
            heading,
            block + "\n" + heading,
            1,
        )

    DOC_PATH.write_text(
        updated,
        encoding="utf-8",
    )

    print("[UPDATED] Markdown visualisations")


def main():

    print(
        "SEMANTIC AMBIGUITY VISUALISATIONS"
    )

    print("=" * 70)

    report = load_report()

    original_hash = hash_file(REPORT_PATH)

    print("[PASS] Report fingerprint")

    FIGURE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    configure_style()

    paths = [
        plot_strict_vs_best(report),
        plot_reference_outcomes(report),
        plot_subject_performance(report),
        plot_pairwise_errors(report),
    ]

    update_markdown()

    if hash_file(REPORT_PATH) != original_hash:

        raise ValueError(
            "Source report was modified."
        )

    print("\nFINAL VISUALISATION VALIDATION")

    print("=" * 70)

    for path in paths:

        print(
            f"[PASS] {path.name} | "
            f"{path.stat().st_size:,} bytes"
        )

    print("Figures generated:", len(paths))
    print("Resolution: 300 DPI")
    print("Source report unchanged: PASS")
    print("Markdown updated: PASS")
    print("API requests: 0")

    print("\nFigure directory:")
    print(FIGURE_DIR)

    print("\nAmbiguity visualisations generated.")


if __name__ == "__main__":

    main()
