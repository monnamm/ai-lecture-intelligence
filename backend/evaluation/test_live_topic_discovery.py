
import json
import os
import time

from pathlib import Path
from dotenv import load_dotenv
from google import genai

from lecture_topic_grouper import (
    build_concept_index,
    discover_lecture_topics,
)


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
    / "ai_topic_grouped_summary_30min_v2.json"
)


def main():
    load_dotenv(BACKEND_DIR / ".env")

    api_key = os.getenv("GEMINI_API_KEY")
    model = os.getenv("GEMINI_MODEL")

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing."
        )

    if not model:
        raise RuntimeError(
            "GEMINI_MODEL is missing."
        )

    client = genai.Client(
        api_key=api_key
    )

    data = json.loads(
        INPUT_PATH.read_text(encoding="utf-8")
    )

    original_index = build_concept_index(data)

    print("LIVE AI TOPIC DISCOVERY")
    print("=" * 60)

    print(f"Model: {model}")
    print(f"Original concepts: {len(original_index)}")

    start_time = time.perf_counter()

    result = discover_lecture_topics(
        organised_summary=data,
        client=client,
        model=model,
    )

    elapsed_time = (
        time.perf_counter() - start_time
    )

    print("\nAI-GENERATED STUDY SECTIONS")
    print("=" * 60)

    reconstructed_ids = []

    for section in result["sections"]:
        print(
            f"\n{section['section_id']} | "
            f"{section['title']}"
        )

        print("-" * 60)

        print(
            f"Concepts: {section['concept_count']}"
        )

        print(
            f"Timestamp range: "
            f"{section['start_timestamp']} - "
            f"{section['last_concept_timestamp']}"
        )

        for concept in section["concepts"]:
            concept_id = concept["concept_id"]

            reconstructed_ids.append(concept_id)

            assert concept == original_index[concept_id], (
                f"Original record modified: {concept_id}"
            )

            print(
                f"  {concept_id} | "
                f"[{concept['timestamp']}] "
                f"{concept['concept']}"
            )

    # Verify complete concept preservation.

    assert len(reconstructed_ids) == len(
        original_index
    )

    assert len(set(reconstructed_ids)) == len(
        reconstructed_ids
    )

    assert set(reconstructed_ids) == set(
        original_index
    )

    assert result["total_concepts"] == len(
        original_index
    )

    retention = (
        len(reconstructed_ids)
        / len(original_index)
        * 100
        if original_index
        else 100.0
    )

    print("\nEVALUATION RESULTS")
    print("=" * 60)

    print(
        f"Original concepts: "
        f"{len(original_index)}"
    )

    print(
        f"Reconstructed concepts: "
        f"{len(reconstructed_ids)}"
    )

    print(
        f"Generated sections: "
        f"{result['section_count']}"
    )

    print(
        f"Concept retention: {retention:.2f}%"
    )

    print("Missing concepts: 0")
    print("Duplicate concepts: 0")
    print("Modified concept records: 0")

    print(
        f"Processing time: "
        f"{elapsed_time:.2f} seconds"
    )

    result["evaluation"] = {
        "original_concepts": len(original_index),
        "reconstructed_concepts": len(
            reconstructed_ids
        ),
        "concept_retention_percent": retention,
        "missing_concepts": 0,
        "duplicate_concepts": 0,
        "modified_concept_records": 0,
        "processing_time_seconds": round(
            elapsed_time,
            2,
        ),
    }

    OUTPUT_PATH.write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\nSaved to:")
    print(OUTPUT_PATH)

    print(
        "\nLive AI topic discovery completed."
    )


if __name__ == "__main__":
    main()
