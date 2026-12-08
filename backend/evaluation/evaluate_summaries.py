
import json
from pathlib import Path


DATASET_PATH = Path(__file__).parent / "automata_eval.json"



def evaluate_timestamps(
    expected_concepts: list[dict],
    predicted_concepts: list[dict],
) -> dict:
    expected = {
        item["concept_id"]: item["timestamp"]
        for item in expected_concepts
    }

    predicted = {
        item["concept_id"]: item["timestamp"]
        for item in predicted_concepts
    }

    results = []
    correct = 0

    for concept_id, expected_timestamp in expected.items():
        predicted_timestamp = predicted.get(concept_id)

        is_correct = predicted_timestamp == expected_timestamp

        if is_correct:
            correct += 1

        results.append({
            "concept_id": concept_id,
            "expected": expected_timestamp,
            "predicted": predicted_timestamp,
            "correct": is_correct,
        })

    missing_concepts = sorted(
        set(expected) - set(predicted)
    )

    unexpected_concepts = sorted(
        set(predicted) - set(expected)
    )

    total = len(expected)
    accuracy = correct / total if total else 0.0

    return {
        "correct": correct,
        "total": total,
        "accuracy": round(accuracy, 4),
        "missing_concepts": missing_concepts,
        "unexpected_concepts": unexpected_concepts,
        "results": results,
    }



if __name__ == "__main__":
    with DATASET_PATH.open("r", encoding="utf-8") as file:
        dataset = json.load(file)

    # Simulated predictions with one incorrect timestamp.
    # These are NOT live Gemini predictions.
    predicted_concepts = [
        {
            "concept_id": "finite_automaton",
            "timestamp": "00:00:25",
        },
        {
            "concept_id": "state_transition",
            "timestamp": "00:01:10",
        },
        {
            "concept_id": "accepting_state",
            "timestamp": "00:01:10",
        },
    ]

    report = evaluate_timestamps(
        dataset["expected_concepts"],
        predicted_concepts,
    )

    print(json.dumps(report, ensure_ascii=False, indent=2))

    assert report["correct"] == 2
    assert report["total"] == 3
    assert report["accuracy"] == 0.6667

    print("\nTEST PASSED: Incorrect timestamp detected.")
