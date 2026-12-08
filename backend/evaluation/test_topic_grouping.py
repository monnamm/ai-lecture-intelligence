
import json
from pathlib import Path

from lecture_organiser import group_concepts_by_topic


BACKEND_DIR = Path(__file__).resolve().parents[1]

INPUT_PATH = (
    BACKEND_DIR
    / "data"
    / "real_lectures"
    / "structured_summary_30min_v2.json"
)

OUTPUT_PATH = (
    BACKEND_DIR
    / "data"
    / "real_lectures"
    / "topic_grouped_summary_30min_v2.json"
)


def collect_concepts(data):
    """
    Find concept records in the existing structured summary.
    """

    if isinstance(data, dict):
        if all(
            key in data
            for key in ("concept", "explanation", "timestamp")
        ):
            yield data
            return

        for value in data.values():
            yield from collect_concepts(value)

    elif isinstance(data, list):
        for item in data:
            yield from collect_concepts(item)


def main():
    data = json.loads(
        INPUT_PATH.read_text(encoding="utf-8")
    )

    concepts = list(collect_concepts(data))

    organised_summary = {
        "chunk_count": data.get("chunk_count", 6),
        "total_concepts": len(concepts),
        "explained_concepts": [
            concept
            for concept in concepts
            if concept.get("classification") == "explained"
        ],
        "mentioned_concepts": [
            concept
            for concept in concepts
            if concept.get("classification") == "mentioned"
        ],
        "uncertain_concepts": [
            concept
            for concept in concepts
            if concept.get("classification")
            not in {"explained", "mentioned"}
        ],
    }

    grouped = group_concepts_by_topic(
        organised_summary
    )

    print("\nTOPIC-GROUPED LECTURE SUMMARY")
    print("=" * 60)

    for section in grouped["sections"]:
        print(f"\n{section['title']}")
        print("-" * 60)

        for concept in section["concepts"]:
            print(
                f"[{concept['timestamp']}] "
                f"{concept['concept']}"
            )

    print("\nSUMMARY")
    print("-" * 60)
    print(
        f"Sections: {grouped['section_count']}"
    )
    print(
        f"Concepts: {grouped['total_concepts']}"
    )

    grouped_count = sum(
        len(section["concepts"])
        for section in grouped["sections"]
    )

    assert grouped_count == len(concepts), (
        "Some concepts were lost during grouping."
    )

    OUTPUT_PATH.write_text(
        json.dumps(
            grouped,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print(f"\nSaved to: {OUTPUT_PATH}")
    print("Topic grouping completed.")


if __name__ == "__main__":
    main()
