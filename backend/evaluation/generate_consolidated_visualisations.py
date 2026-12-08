
import hashlib
import json
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from matplotlib.ticker import PercentFormatter


BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_DIR = BACKEND_DIR.parent

REPORT_PATH = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "consolidated_robustness_report.json"
)

MARKDOWN_PATH = (
    PROJECT_DIR
    / "docs"
    / "consolidated_robustness_evaluation.md"
)

FIGURE_DIR = (
    PROJECT_DIR
    / "docs"
    / "figures"
    / "consolidated_robustness"
)

EXPECTED_REPORT_SHA256 = (
    "beb651ad366d5f8329c9c009ce4e6a1c2"
    "ed56626d306d5a808fb1aee5004aea7"
)

BASELINE = "v1_baseline"
SEMANTIC_FIRST = "v2_semantic_first"
CANDIDATE = "v3_timestamp_hidden"

BASELINE_COLOUR = "#64748B"
SEMANTIC_COLOUR = "#547CA8"
CANDIDATE_COLOUR = "#16836D"
NEGATIVE_COLOUR = "#C46B55"
NEUTRAL_COLOUR = "#94A3B8"

TEXT_COLOUR = "#1E293B"
GRID_COLOUR = "#E2E8F0"

DPI = 300

START_MARKER = "<!-- CONSOLIDATED_FIGURES_START -->"
END_MARKER = "<!-- CONSOLIDATED_FIGURES_END -->"

FIGURES = (
    "overall_robustness_performance.png",
    "robustness_improvements_regressions.png",
    "experimental_coverage.png",
    "chronology_configuration_evolution.png",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def hash_file(path):
    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def load_report():
    require(
        REPORT_PATH.is_file(),
        "Consolidated report does not exist.",
    )

    require(
        hash_file(REPORT_PATH)
        == EXPECTED_REPORT_SHA256,
        "Consolidated report fingerprint mismatch.",
    )

    report = json.loads(
        REPORT_PATH.read_text(encoding="utf-8")
    )

    require(
        report["consolidated_checks"][
            "aggregate_checks_passed"
        ] is True,
        "Consolidated engineering checks did not pass.",
    )

    require(
        report["production_configuration_selected"]
        is False,
        "Unexpected production configuration decision.",
    )

    require(
        len(report["comparison_rows"]) == 7,
        "Unexpected comparison row count.",
    )

    require(
        len(report["suites"]) == 6,
        "Unexpected evaluation suite count.",
    )

    print("[PASS] Consolidated report fingerprint")

    return report


def configure_style():
    plt.rcParams.update({
        "font.family": "DejaVu Sans",
        "font.size": 11,
        "axes.titlesize": 15,
        "axes.titleweight": "bold",
        "axes.labelsize": 11,
        "axes.labelcolor": TEXT_COLOUR,
        "axes.edgecolor": GRID_COLOUR,
        "xtick.color": TEXT_COLOUR,
        "ytick.color": TEXT_COLOUR,
        "text.color": TEXT_COLOUR,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "legend.frameon": False,
    })


def style_axis(ax, grid_axis="x"):
    ax.set_axisbelow(True)

    ax.grid(
        axis=grid_axis,
        color=GRID_COLOUR,
        linewidth=0.8,
    )

    for spine in ax.spines.values():
        spine.set_visible(False)

    ax.tick_params(length=0)


def wrap_label(value, width=30):
    return "\n".join(
        textwrap.wrap(value, width=width)
    )


def save_figure(fig, filename):
    FIGURE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    path = FIGURE_DIR / filename

    temporary_path = FIGURE_DIR / (
        filename + ".tmp"
    )

    try:
        fig.savefig(
            temporary_path,
            format="png",
            dpi=DPI,
            bbox_inches="tight",
            pad_inches=0.25,
            metadata={
                "Software": (
                    "AI Lecture Intelligence"
                ),
            },
        )

        temporary_path.replace(path)

    finally:
        plt.close(fig)

        if temporary_path.exists():
            temporary_path.unlink()

    require(
        path.is_file()
        and path.stat().st_size > 0,
        f"Figure generation failed: {filename}",
    )

    print(f"[CREATED] {filename}")


def plot_overall_performance(report):
    rows = report["comparison_rows"]

    labels = [
        wrap_label(row["title"])
        for row in rows
    ]

    baseline = np.array([
        row["baseline"] * 100
        for row in rows
    ])

    candidate = np.array([
        row["candidate"] * 100
        for row in rows
    ])

    positions = np.arange(len(rows))
    bar_height = 0.32

    fig, ax = plt.subplots(
        figsize=(12, 7.5)
    )

    baseline_bars = ax.barh(
        positions - bar_height / 2,
        baseline,
        height=bar_height,
        color=BASELINE_COLOUR,
        label="V1 baseline",
    )

    candidate_bars = ax.barh(
        positions + bar_height / 2,
        candidate,
        height=bar_height,
        color=CANDIDATE_COLOUR,
        label="V3 timestamp-hidden",
    )

    ax.bar_label(
        baseline_bars,
        fmt="%.2f%%",
        padding=4,
        fontsize=9,
    )

    ax.bar_label(
        candidate_bars,
        fmt="%.2f%%",
        padding=4,
        fontsize=9,
    )

    ax.set_yticks(positions, labels)
    ax.invert_yaxis()

    ax.set_xlim(0, 113)
    ax.set_xticks(np.arange(0, 101, 20))

    ax.xaxis.set_major_formatter(
        PercentFormatter(xmax=100)
    )

    ax.set_xlabel("Mean pairwise F1")

    ax.set_title(
        "Consolidated robustness performance",
        loc="left",
        pad=22,
    )

    ax.legend(
        loc="lower left",
        bbox_to_anchor=(0, 1.01),
        ncol=2,
    )

    style_axis(ax)

    fig.text(
        0.02,
        0.015,
        (
            "Strict and best-reference ambiguity scores "
            "describe the same experiments.\n"
            "No universal pooled F1 is calculated."
        ),
        fontsize=9,
        color=BASELINE_COLOUR,
    )

    fig.tight_layout(
        rect=(0, 0.07, 1, 1)
    )

    save_figure(
        fig,
        "overall_robustness_performance.png",
    )


def plot_improvements_regressions(report):
    rows = report["comparison_rows"]

    labels = [
        wrap_label(row["title"])
        for row in rows
    ]

    differences = [
        row["difference_pp"]
        for row in rows
    ]

    colours = [
        (
            CANDIDATE_COLOUR
            if value > 1e-9
            else NEGATIVE_COLOUR
            if value < -1e-9
            else NEUTRAL_COLOUR
        )
        for value in differences
    ]

    positions = np.arange(len(rows))

    fig, ax = plt.subplots(
        figsize=(12, 6.5)
    )

    ax.barh(
        positions,
        differences,
        color=colours,
        height=0.55,
    )

    ax.axvline(
        0,
        color=TEXT_COLOUR,
        linewidth=1,
    )

    for position, difference in zip(
        positions,
        differences,
    ):
        offset = (
            0.35
            if difference >= 0
            else -0.35
        )

        ax.text(
            difference + offset,
            position,
            f"{difference:+.2f} pp",
            va="center",
            ha=(
                "left"
                if difference >= 0
                else "right"
            ),
            fontsize=10,
            fontweight="medium",
        )

    ax.set_yticks(positions, labels)
    ax.invert_yaxis()

    ax.set_xlim(
        min(-8, min(differences) - 4),
        max(differences) + 6,
    )

    ax.set_xlabel(
        "V3 minus V1 (percentage points)"
    )

    ax.set_title(
        "Robustness improvements and regressions",
        loc="left",
        pad=18,
    )

    style_axis(ax)

    fig.text(
        0.02,
        0.015,
        (
            "Positive values favour V3. Negative values "
            "favour V1.\n"
            "Differences are descriptive, not estimates "
            "of statistical significance."
        ),
        fontsize=9,
        color=BASELINE_COLOUR,
    )

    fig.tight_layout(
        rect=(0, 0.07, 1, 1)
    )

    save_figure(
        fig,
        "robustness_improvements_regressions.png",
    )


def plot_experimental_coverage(report):
    suites = list(
        report["suites"].values()
    )

    labels = [
        wrap_label(suite["title"], width=24)
        for suite in suites
    ]

    experiments = [
        suite["successful_experiments"]
        for suite in suites
    ]

    concepts = [
        suite["concept_instances"]
        for suite in suites
    ]

    pairs = [
        suite["evaluated_pairs"]
        for suite in suites
    ]

    totals = report["totals"]

    fig, axes = plt.subplots(
        nrows=1,
        ncols=3,
        figsize=(15, 6),
        sharey=True,
    )

    panels = (
        (
            experiments,
            "Successful experiments",
            totals["successful_experiments"],
        ),
        (
            concepts,
            "Concept instances",
            totals["concept_instances"],
        ),
        (
            pairs,
            "Evaluated pairs",
            totals["evaluated_pairs"],
        ),
    )

    positions = np.arange(len(suites))

    for ax, (values, title, total) in zip(
        axes,
        panels,
    ):
        bars = ax.barh(
            positions,
            values,
            color=SEMANTIC_COLOUR,
            height=0.55,
        )

        ax.bar_label(
            bars,
            labels=[
                f"{value:,}"
                for value in values
            ],
            padding=4,
            fontsize=9,
        )

        ax.set_xlim(
            0,
            max(values) * 1.25,
        )

        ax.set_title(
            f"{title}\nTotal: {total:,}",
            fontsize=12,
            pad=15,
        )

        style_axis(ax)

    axes[0].set_yticks(
        positions,
        labels,
    )

    axes[0].invert_yaxis()

    fig.suptitle(
        "Experimental coverage across six evaluation suites",
        fontsize=16,
        fontweight="bold",
    )

    fig.text(
        0.02,
        0.015,
        (
            "Repeated experiments and reused concepts "
            "are not independent observations.\n"
            "The 1,620 ambiguity reference-pair comparisons "
            "are reported separately."
        ),
        fontsize=9,
        color=BASELINE_COLOUR,
    )

    fig.tight_layout(
        rect=(0, 0.08, 1, 0.93)
    )

    save_figure(
        fig,
        "experimental_coverage.png",
    )


def plot_chronology_evolution(report):
    configurations = report["suites"][
        "chronology_comparison"
    ]["configurations"]

    keys = (
        BASELINE,
        SEMANTIC_FIRST,
        CANDIDATE,
    )

    labels = (
        "V1\nBaseline",
        "V2\nSemantic-first",
        "V3\nTimestamp-hidden",
    )

    values = [
        configurations[key]["mean_f1"] * 100
        for key in keys
    ]

    colours = (
        BASELINE_COLOUR,
        SEMANTIC_COLOUR,
        CANDIDATE_COLOUR,
    )

    fig, ax = plt.subplots(
        figsize=(9, 6)
    )

    bars = ax.bar(
        labels,
        values,
        color=colours,
        width=0.52,
    )

    ax.bar_label(
        bars,
        fmt="%.2f%%",
        padding=6,
        fontsize=12,
        fontweight="bold",
    )

    ax.set_ylim(0, 110)
    ax.set_yticks(np.arange(0, 101, 20))

    ax.yaxis.set_major_formatter(
        PercentFormatter(xmax=100)
    )

    ax.set_ylabel("Mean pairwise F1")

    ax.set_title(
        "Chronology robustness: configuration evolution",
        loc="left",
        pad=18,
    )

    style_axis(
        ax,
        grid_axis="y",
    )

    first_improvement = (
        values[1] - values[0]
    )

    second_improvement = (
        values[2] - values[1]
    )

    ax.text(
        0.5,
        45,
        f"+{first_improvement:.2f} pp",
        ha="center",
        bbox={
            "facecolor": "white",
            "edgecolor": GRID_COLOUR,
            "boxstyle": "round,pad=0.4",
        },
    )

    ax.text(
        1.5,
        45,
        f"+{second_improvement:.2f} pp",
        ha="center",
        bbox={
            "facecolor": "white",
            "edgecolor": GRID_COLOUR,
            "boxstyle": "round,pad=0.4",
        },
    )

    fig.text(
        0.02,
        0.015,
        (
            "Nine chronology variants per configuration.\n"
            "The development benchmark informed prompt design; "
            "these contrasts are not independent causal estimates."
        ),
        fontsize=9,
        color=BASELINE_COLOUR,
    )

    fig.tight_layout(
        rect=(0, 0.08, 1, 1)
    )

    save_figure(
        fig,
        "chronology_configuration_evolution.png",
    )


def update_markdown():
    require(
        MARKDOWN_PATH.is_file(),
        "Consolidated Markdown report is missing.",
    )

    content = MARKDOWN_PATH.read_text(
        encoding="utf-8"
    )

    start_count = content.count(START_MARKER)
    end_count = content.count(END_MARKER)

    require(
        start_count == end_count
        and start_count <= 1,
        "Invalid existing visualisation markers.",
    )

    if start_count == 1:
        start = content.index(START_MARKER)
        end = content.index(END_MARKER)

        require(
            start < end,
            "Visualisation markers are out of order.",
        )

        end += len(END_MARKER)

        content = (
            content[:start].rstrip()
            + "\n\n"
            + content[end:].lstrip()
        )

    heading = "## Limitations"

    require(
        content.count(heading) == 1,
        "Could not locate unique limitations heading.",
    )

    relative_directory = (
        "figures/consolidated_robustness"
    )

    block = "\n".join([
        START_MARKER,
        "",
        "## Consolidated visualisations",
        "",
        "### Overall robustness performance",
        "",
        (
            "![Overall robustness performance]"
            f"({relative_directory}/"
            "overall_robustness_performance.png)"
        ),
        "",
        "### Improvements and regressions",
        "",
        (
            "![Robustness improvements and regressions]"
            f"({relative_directory}/"
            "robustness_improvements_regressions.png)"
        ),
        "",
        "### Experimental coverage",
        "",
        (
            "![Experimental coverage]"
            f"({relative_directory}/"
            "experimental_coverage.png)"
        ),
        "",
        "### Chronology configuration evolution",
        "",
        (
            "![Chronology configuration evolution]"
            f"({relative_directory}/"
            "chronology_configuration_evolution.png)"
        ),
        "",
        END_MARKER,
        "",
        "",
    ])

    updated = content.replace(
        heading,
        block + heading,
        1,
    )

    temporary_path = MARKDOWN_PATH.with_suffix(
        ".md.tmp"
    )

    temporary_path.write_text(
        updated,
        encoding="utf-8",
    )

    temporary_path.replace(
        MARKDOWN_PATH
    )

    saved = MARKDOWN_PATH.read_text(
        encoding="utf-8"
    )

    require(
        saved.count(START_MARKER) == 1
        and saved.count(END_MARKER) == 1,
        "Markdown visualisation verification failed.",
    )

    for filename in FIGURES:
        require(
            saved.count(
                f"{relative_directory}/{filename}"
            ) == 1,
            f"Missing or duplicate figure link: {filename}",
        )

    print("[UPDATED] Markdown visualisations")


def validate_outputs():
    print("\nFINAL VISUALISATION VALIDATION")
    print("=" * 75)

    for filename in FIGURES:
        path = FIGURE_DIR / filename

        require(
            path.is_file()
            and path.stat().st_size > 0,
            f"Missing figure: {filename}",
        )

        with path.open("rb") as file:
            signature = file.read(8)

        require(
            signature == b"\x89PNG\r\n\x1a\n",
            f"Invalid PNG signature: {filename}",
        )

        print(
            f"[PASS] {filename} | "
            f"{path.stat().st_size:,} bytes"
        )

    require(
        hash_file(REPORT_PATH)
        == EXPECTED_REPORT_SHA256,
        "Source report changed during visualisation.",
    )

    print(f"Figures generated: {len(FIGURES)}")
    print(f"Requested resolution: {DPI} DPI")
    print("Source report unchanged: PASS")
    print("Markdown updated: PASS")
    print("API requests: 0")
    print("Production configuration selected: False")

    print("\nFigure directory:")
    print(FIGURE_DIR)


def main():
    print("CONSOLIDATED ROBUSTNESS VISUALISATIONS")
    print("=" * 75)

    report = load_report()

    configure_style()

    plot_overall_performance(report)
    plot_improvements_regressions(report)
    plot_experimental_coverage(report)
    plot_chronology_evolution(report)

    update_markdown()
    validate_outputs()

    print(
        "\nConsolidated visualisations generated."
    )


if __name__ == "__main__":
    main()
