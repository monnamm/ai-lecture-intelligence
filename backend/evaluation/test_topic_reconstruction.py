
import json
from pathlib import Path
from copy import deepcopy

from lecture_topic_grouper import (
    build_concept_index,
    reconstruct_topic_sections,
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
    / "reconstructed_topic_summary_test.json"
)


def main():
    data = json.loads(
        INPUT_PATH.read_text(encoding="utf-8")
    )

    concept_index = build_concept_index(data)

    original_index = deepcopy(concept_index)

    # Simulated Gemini response.
    # Sections and concept IDs are deliberately
    # supplied in reverse chronological order.

    mock_response = {
        "sections": [
            {
                "title": "בניית אוטומט ומצבים מקבלים",
                "concept_ids": [
                    "C013",
                    "C012",
                    "C011",
                    "C010",
                ],
            },
            {
                "title": "אוטומט סופי לא דטרמיניסטי",
                "concept_ids": [
                    "C009",
                    "C008",
                    "C007",
                    "C006",
                    "C005",
                ],
            },
            {
                "title": "פונקציית המעברים והוכחות",
                "concept_ids": [
                    "C004",
                    "C003",
                    "C002",
                    "C001",
                ],
            },
        ]
    }

    result = reconstruct_topic_sections(
        mock_response,
        concept_index,
    )

    print("TOPIC RECONSTRUCTION TESTS")
    print("=" * 60)

    # Test 1: Section count.
    assert result["section_count"] == 3

    print("[PASS] Correct section count")

    # Test 2: Concept retention.
    assert result["total_concepts"] == 13

    print("[PASS] All 13 concepts retained")

    # Test 3: Chronological section ordering.
    section_starts = [
        section["start_timestamp"]
        for section in result["sections"]
    ]

    assert section_starts == sorted(section_starts)

    print("[PASS] Sections ordered chronologically")

    # Test 4: Chronological concept ordering.
    for section in result["sections"]:
        timestamps = [
            concept["timestamp"]
            for concept in section["concepts"]
        ]

        assert timestamps == sorted(timestamps)

    print("[PASS] Concepts ordered chronologically")

    # Test 5: Original content preservation.
    reconstructed_ids = []

    for section in result["sections"]:
        for concept in section["concepts"]:
            concept_id = concept["concept_id"]

            reconstructed_ids.append(concept_id)

            assert concept == original_index[concept_id]

    print("[PASS] Original concept records preserved")

    # Test 6: No missing or duplicate IDs.
    assert len(reconstructed_ids) == len(concept_index)

    assert len(set(reconstructed_ids)) == len(
        reconstructed_ids
    )

    assert set(reconstructed_ids) == set(concept_index)

    print("[PASS] No missing or duplicate concept IDs")

    # Test 7: Invalid grouping rejected.
    invalid_response = {
        "sections": [
            {
                "title": "Invalid section",
                "concept_ids": ["C999"],
            }
        ]
    }

    try:
        reconstruct_topic_sections(
            invalid_response,
            concept_index,
        )

    except ValueError:
        print("[PASS] Invalid grouping rejected")

    else:
        raise AssertionError(
            "Invalid grouping was accepted."
        )

    # Test 8: Original index remains unchanged.
    assert concept_index == original_index

    print("[PASS] Original index unchanged")

    # Test 9: Reconstructed records are independent.
    independent_result = reconstruct_topic_sections(
        mock_response,
        concept_index,
    )

    independent_result["sections"][0]["concepts"][0][
        "explanation"
    ] = "Modified test explanation"

    assert concept_index == original_index

    print("[PASS] Reconstructed records are independent")

    print("\nRECONSTRUCTED STUDY SECTIONS")
    print("=" * 60)

    for section in result["sections"]:
        print(
            f"\n{section['section_id']} | "
            f"{section['title']}"
        )

        print(
            f"Concepts: {section['concept_count']}"
        )

        print(
            f"Timestamp range: "
            f"{section['start_timestamp']} - "
            f"{section['last_concept_timestamp']}"
        )

        for concept in section["concepts"]:
            print(
                f"  {concept['concept_id']} | "
                f"[{concept['timestamp']}] "
                f"{concept['concept']}"
            )

    OUTPUT_PATH.write_text(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    print("\n" + "=" * 60)
    print("All 9 reconstruction tests passed.")
    print(f"Saved to: {OUTPUT_PATH}")


if __name__ == "__main__":
    main()
