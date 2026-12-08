
from test_live_evaluation import map_predictions

predictions = [
    {
        "concept": "אוטומט סופי",
        "timestamp": "00:00:25",
    },
    {
        "concept": "מושג מומצא",
        "timestamp": "00:00:45",
    },
    {
        "concept": "אוטומט סופי",
        "timestamp": "00:01:10",
    },
]

mapped = map_predictions(predictions)

assert mapped[0]["concept_id"] == "finite_automaton"
assert mapped[1]["concept_id"] == "unmatched_1"
assert mapped[2]["concept_id"] == "duplicate_2"

print("TEST PASSED: Unmatched and duplicate concepts preserved.")
