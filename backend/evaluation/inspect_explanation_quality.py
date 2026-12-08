
import json
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent

SUMMARY_PATH = (
    BACKEND_DIR
    / "data"
    / "real_lectures"
    / "structured_summary_30min.json"
)


def inspect_explanations():
    data = json.loads(
        SUMMARY_PATH.read_text(encoding="utf-8")
    )

    explained = data.get("explained_concepts", [])

    print("\nEXPLANATION QUALITY INSPECTION")
    print("=" * 60)

    short_explanations = []
    missing_evidence = []

    for concept in explained:
        name = concept["concept"]
        explanation = concept.get(
            "explanation", ""
        ).strip()

        word_count = len(explanation.split())

        if word_count < 15:
            short_explanations.append(
                {
                    "concept": name,
                    "timestamp": concept["timestamp"],
                    "word_count": word_count,
                    "explanation": explanation,
                }
            )

        if not concept.get("evidence_timestamp"):
            missing_evidence.append(name)

    print(f"Explained concepts: {len(explained)}")
    print(
        "Short explanations (<15 words): "
        f"{len(short_explanations)}"
    )
    print(
        "Missing evidence timestamps: "
        f"{len(missing_evidence)}"
    )

    print("\nSHORT EXPLANATIONS")
    print("-" * 60)

    for item in short_explanations:
        print(
            f"\n[{item['timestamp']}] "
            f"{item['concept']}"
        )
        print(f"Words: {item['word_count']}")
        print(item["explanation"])

    print("\nMISSING EVIDENCE TIMESTAMPS")
    print("-" * 60)

    for name in missing_evidence:
        print(name)

    print("\nInspection completed.")


if __name__ == "__main__":
    inspect_explanations()
