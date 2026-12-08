
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from lecture_merger import (
    merge_chunk_summaries,
    resolve_concept_id,
)


def test_alias_resolution():
    examples = {
        "פונקציית המעברים המשוכללת (delta star)": "delta_star",
        "הגדרת דלתא סטאר (Delta Star)": "delta_star",
        "הוכחה באינדוקציה על מילים": "induction_proof",
        "הגדרת קבלת מילה באוטומט": "word_acceptance",
        "הגדרה רקורסיבית": "recursive_definition",
        "מעברי אפסילון": "epsilon_transitions",
        "השוואה בין DFA ל-NFA": "dfa_nfa_comparison",
        "השוואה בין NFA ל-DFA": "dfa_nfa_comparison",
    }

    for name, expected_id in examples.items():
        actual_id = resolve_concept_id(name)

        assert actual_id == expected_id, (
            f"{name}: expected {expected_id}, got {actual_id}"
        )



def test_earliest_occurrence():
    chunks = [
        {
            "chunk_id": 2,
            "key_concepts": [
                {
                    "concept": "הגדרת דלתא סטאר",
                    "explanation": "Later occurrence.",
                    "timestamp": "00:07:34",
                }
            ],
        },
        {
            "chunk_id": 1,
            "key_concepts": [
                {
                    "concept": "פונקציית המעברים המשוכללת",
                    "explanation": "Earlier occurrence.",
                    "timestamp": "00:03:46",
                }
            ],
        },
    ]

    result = merge_chunk_summaries(chunks)

    assert result["concept_count"] == 1
    assert result["key_concepts"][0]["concept_id"] == "delta_star"
    assert result["key_concepts"][0]["timestamp"] == "00:03:46"
    assert result["key_concepts"][0]["source_chunk"] == 1


def test_distinct_concepts():
    chunks = [
        {
            "chunk_id": 1,
            "key_concepts": [
                {
                    "concept": "הגדרה רקורסיבית",
                    "explanation": "Recursive definition.",
                    "timestamp": "00:05:33",
                },
                {
                    "concept": "הוכחה באינדוקציה",
                    "explanation": "Induction proof.",
                    "timestamp": "00:08:21",
                },
                {
                    "concept": "הגדרת קבלת מילה באוטומט",
                    "explanation": "Word acceptance.",
                    "timestamp": "00:13:36",
                },
            ],
        }
    ]

    result = merge_chunk_summaries(chunks)

    assert result["concept_count"] == 3

    ids = {
        concept["concept_id"]
        for concept in result["key_concepts"]
    }

    assert ids == {
        "recursive_definition",
        "induction_proof",
        "word_acceptance",
    }


if __name__ == "__main__":
    test_alias_resolution()
    test_earliest_occurrence()
    test_distinct_concepts()

    print("Enhanced Hebrew concept merger tests passed.")
