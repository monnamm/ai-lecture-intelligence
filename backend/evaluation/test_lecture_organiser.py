
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from lecture_organiser import organise_concepts


def test_organiser():
    merged_summary = {
        "chunk_count": 1,
        "key_concepts": [
            {
                "concept_id": "epsilon_transitions",
                "concept": "מעברי אפסילון",
                "timestamp": "00:01:32",
                "explanation": "Epsilon transitions.",
                "source_chunk": 1,
            },
            {
                "concept_id": "delta_star",
                "concept": "פונקציית המעברים המשוכללת",
                "timestamp": "00:03:46",
                "explanation": "Extended transition function.",
                "source_chunk": 1,
            },
            {
                "concept_id": "induction_proof",
                "concept": "הוכחה באינדוקציה",
                "timestamp": "00:08:21",
                "explanation": "Proof by induction.",
                "source_chunk": 1,
            },
        ],
    }

    classifications = [
        {
            "concept": "מעברי אפסילון",
            "timestamp": "00:01:32",
            "classification": "mentioned",
            "reasoning": "Only briefly introduced.",
            "evidence_timestamp": "00:01:32",
        },
        {
            "concept": "פונקציית המעברים המשוכללת",
            "timestamp": "00:03:46",
            "classification": "explained",
            "reasoning": "Formally defined.",
            "evidence_timestamp": "00:03:46",
        },
    ]

    result = organise_concepts(
        merged_summary,
        classifications,
    )

    assert result["total_concepts"] == 3

    assert len(result["explained_concepts"]) == 1
    assert len(result["mentioned_concepts"]) == 1
    assert len(result["uncertain_concepts"]) == 1

    assert (
        result["explained_concepts"][0]["concept_id"]
        == "delta_star"
    )

    assert (
        result["mentioned_concepts"][0]["concept_id"]
        == "epsilon_transitions"
    )

    assert (
        result["uncertain_concepts"][0]["concept_id"]
        == "induction_proof"
    )

    print("Lecture organiser tests passed.")


if __name__ == "__main__":
    test_organiser()
