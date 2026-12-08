"""
Generate a deterministic, labelled concept-merging benchmark.

No external AI services are used.
"""

import json
from pathlib import Path
from collections import Counter
from hashlib import sha256


OUTPUT = (
    Path(__file__).resolve().parent
    / "merger_datasets"
    / "labelled_benchmark_v1.json"
)


DOMAINS = [
    {
        "domain": "computability",
        "name": "דלתא סטאר",
        "explanation": "The extended transition function processes words.",
        "paraphrase_name": "Extended transition function",
        "paraphrase": "Delta star processes an entire input word.",
        "related_name": "הגדרה רקורסיבית של דלתא סטאר",
        "related": "The function is defined recursively.",
        "additional": "The empty word leaves the state unchanged.",
        "contradiction": "The function processes only single symbols.",
        "context_a": "DFA word acceptance",
        "context_b": "NFA word acceptance",
    },
    {
        "domain": "machine_learning",
        "name": "Gradient descent",
        "explanation": "An algorithm that moves against the gradient.",
        "paraphrase_name": "Gradient descent optimisation",
        "paraphrase": "Parameters move in the negative gradient direction.",
        "related_name": "Gradient descent update rule",
        "related": "The learning rate scales the gradient update.",
        "additional": "An excessive learning rate may cause divergence.",
        "contradiction": "The algorithm moves along the positive gradient.",
        "context_a": "x + y",
        "context_b": "x - y",
    },
    {
        "domain": "operating_systems",
        "name": "Deadlock",
        "explanation": "Processes wait indefinitely for resources.",
        "paraphrase_name": "Deadlock",
        "paraphrase": "Processes remain blocked while waiting for resources.",
        "related_name": "Deadlock prevention",
        "related": "Break at least one necessary deadlock condition.",
        "additional": "Circular wait is a necessary condition.",
        "contradiction": "All waiting processes are guaranteed to progress.",
        "context_a": "Preemptive scheduling",
        "context_b": "Non-preemptive scheduling",
    },
    {
        "domain": "psychology",
        "name": "Classical conditioning",
        "explanation": "Learning through association between stimuli.",
        "paraphrase_name": "Pavlovian conditioning",
        "paraphrase": "Learning occurs by associating stimuli.",
        "related_name": "Extinction in classical conditioning",
        "related": "The conditioned response weakens.",
        "additional": "Spontaneous recovery may occur after extinction.",
        "contradiction": "Learning occurs without stimulus association.",
        "context_a": "Positive reinforcement",
        "context_b": "Negative reinforcement",
    },
    {
        "domain": "economics",
        "name": "Inflation",
        "explanation": "A sustained increase in the general price level.",
        "paraphrase_name": "Inflation",
        "paraphrase": "The overall level of prices rises persistently.",
        "related_name": "Inflation measurement",
        "related": "Price indices measure changes in prices.",
        "additional": "Inflation reduces purchasing power, all else equal.",
        "contradiction": "A sustained decrease in the general price level.",
        "context_a": "Nominal interest rate",
        "context_b": "Real interest rate",
    },
    {
        "domain": "computational_biology",
        "name": "Sequence alignment",
        "explanation": "Correspondence between biological sequences.",
        "paraphrase_name": "Biological sequence alignment",
        "paraphrase": "Establishing correspondence between biological sequences.",
        "related_name": "Sequence alignment scoring",
        "related": "Matches and gaps receive numerical scores.",
        "additional": "Gap penalties influence the resulting alignment.",
        "contradiction": "The method does not compare biological sequences.",
        "context_a": "Global alignment",
        "context_b": "Local alignment",
    },
]


def record(name, explanation, timestamp):
    return {
        "concept": name,
        "explanation": explanation,
        "timestamp": timestamp,
    }


def build_benchmark():
    cases = []

    for domain in DOMAINS:
        name = domain["name"]
        explanation = domain["explanation"]

        first = record(
            name,
            explanation,
            "00:01:00",
        )

        variants = [
            (
                "exact_duplicate",
                first,
                record(name, explanation, "00:02:00"),
                True,
            ),
            (
                "whitespace_variation",
                first,
                record(
                    name,
                    explanation.replace(" ", "   "),
                    "00:02:00",
                ),
                True,
            ),
            (
                "semantic_paraphrase",
                first,
                record(
                    domain["paraphrase_name"],
                    domain["paraphrase"],
                    "00:02:00",
                ),
                True,
            ),
            (
                "related_concept",
                first,
                record(
                    domain["related_name"],
                    domain["related"],
                    "00:02:00",
                ),
                False,
            ),
            (
                "additional_information",
                first,
                record(
                    name,
                    explanation + " " + domain["additional"],
                    "00:02:00",
                ),
                False,
            ),
            (
                "contradictory_explanation",
                first,
                record(
                    name,
                    domain["contradiction"],
                    "00:02:00",
                ),
                False,
            ),
            (
                "outside_merge_window",
                first,
                record(name, explanation, "00:07:00"),
                False,
            ),
            (
                "distinct_context",
                record(
                    domain["context_a"],
                    "A context-specific academic concept.",
                    "00:01:00",
                ),
                record(
                    domain["context_b"],
                    "A context-specific academic concept.",
                    "00:02:00",
                ),
                False,
            ),
        ]

        for category, first_record, second_record, remove in variants:
            cases.append({
                "case_id": f"M{len(cases) + 1:03d}",
                "domain": domain["domain"],
                "category": category,
                "expected_removal": remove,
                "chunk_summaries": [
                    {
                        "chunk_id": 1,
                        "key_concepts": [first_record],
                    },
                    {
                        "chunk_id": 2,
                        "key_concepts": [second_record],
                    },
                ],
            })

    return {
        "benchmark_version": "1.0.0",
        "merge_window_seconds": 300,
        "label_source": "synthetic design labels",
        "cases": cases,
    }


def main():
    benchmark = build_benchmark()
    cases = benchmark["cases"]

    assert len(cases) == 48

    labels = Counter(
        case["expected_removal"]
        for case in cases
    )

    assert labels[True] == 18
    assert labels[False] == 30

    assert len({
        case["case_id"] for case in cases
    }) == 48

    content = (
        json.dumps(
            benchmark,
            ensure_ascii=False,
            indent=2,
        ) + "\n"
    ).encode("utf-8")

    OUTPUT.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    if OUTPUT.exists():
        assert OUTPUT.read_bytes() == content, (
            "Existing benchmark differs. "
            "Do not overwrite frozen evidence."
        )
    else:
        with OUTPUT.open("xb") as file:
            file.write(content)

    print("=" * 65)
    print("LABELLED MERGER BENCHMARK CREATED")
    print("=" * 65)

    for domain, count in sorted(
        Counter(
            case["domain"] for case in cases
        ).items()
    ):
        print(f"[PASS] {domain}: {count} cases")

    print("\nTotal cases:", len(cases))
    print("Duplicate cases:", labels[True])
    print("Preservation cases:", labels[False])
    print("Unique case IDs: VERIFIED")
    print("Benchmark SHA-256:", sha256(content).hexdigest())
    print("Output:", OUTPUT)
    print("Gemini API requests: 0")


if __name__ == "__main__":
    main()
