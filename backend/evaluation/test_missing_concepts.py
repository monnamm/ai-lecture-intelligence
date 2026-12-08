
import json
from pathlib import Path

from evaluate_summaries import evaluate_timestamps

dataset_path = Path(__file__).parent / "automata_eval.json"

with dataset_path.open("r", encoding="utf-8") as file:
    dataset = json.load(file)

# Simulated output:
# - finite_automaton is correct
# - state_transition is missing
# - accepting_state has an incorrect timestamp
# - invented_concept is unexpected
predictions = [
    {
        "concept_id": "finite_automaton",
        "timestamp": "00:00:25",
    },
    {
        "concept_id": "accepting_state",
        "timestamp": "00:00:45",
    },
    {
        "concept_id": "invented_concept",
        "timestamp": "00:01:10",
    },
]

report = evaluate_timestamps(
    dataset["expected_concepts"],
    predictions,
)

print(json.dumps(report, ensure_ascii=False, indent=2))

assert report["correct"] == 1
assert report["total"] == 3
assert report["accuracy"] == 0.3333

assert report["missing_concepts"] == ["state_transition"]
assert report["unexpected_concepts"] == ["invented_concept"]

print("\nTEST PASSED: Missing and unexpected concepts detected.")
