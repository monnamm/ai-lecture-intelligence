
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from lecture_merger import merge_chunk_summaries


def make_concept(name, timestamp):
    return {
        "concept": name,
        "explanation": "Test explanation",
        "timestamp": timestamp,
    }


def main():
    summaries = [
        {
            "chunk_id": 1,
            "key_concepts": [
                make_concept(
                    "הוכחה באינדוקציה",
                    "00:08:00",
                ),
            ],
        },
        {
            "chunk_id": 2,
            "key_concepts": [
                make_concept(
                    "הוכחת טענה באינדוקציה",
                    "00:11:00",
                ),
            ],
        },
        {
            "chunk_id": 3,
            "key_concepts": [
                make_concept(
                    "הוכחה באינדוקציה",
                    "00:25:00",
                ),
            ],
        },
    ]

    result = merge_chunk_summaries(
        summaries,
        merge_window_seconds=300,
    )

    assert result["concept_count"] == 2, result

    assert [
        concept["timestamp"]
        for concept in result["key_concepts"]
    ] == [
        "00:08:00",
        "00:25:00",
    ]

    print("Temporal concept merger tests passed.")


if __name__ == "__main__":
    main()
