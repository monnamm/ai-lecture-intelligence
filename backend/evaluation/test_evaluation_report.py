
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from evaluation.evaluation_report import build_evaluation_report


expected = [
    {
        "concept_id": "finite_automaton",
        "timestamp": "00:00:25",
    },
    {
        "concept_id": "state_transition",
        "timestamp": "00:00:45",
    },
    {
        "concept_id": "accepting_state",
        "timestamp": "00:01:10",
    },
]

predicted = [
    {
        "concept_id": "finite_automaton",
        "timestamp": "00:00:25",
    },
    {
        "concept_id": "state_transition",
        "timestamp": "00:00:50",
    },
    {
        "concept_id": "unmatched_2",
        "timestamp": "00:01:10",
    },
]

report = build_evaluation_report(expected, predicted)

print("\nCOMBINED EVALUATION REPORT")
print("=" * 60)
print(json.dumps(report, indent=2, ensure_ascii=False))

concepts = report["concept_evaluation"]
timestamps = report["timestamp_evaluation"]

assert concepts["true_positives"] == 2
assert concepts["false_positives"] == 1
assert concepts["false_negatives"] == 1

assert abs(concepts["f1"] - 2 / 3) < 1e-9

assert timestamps["correct"] == 1
assert timestamps["total"] == 3
assert abs(timestamps["accuracy"] - 1 / 3) < 1e-4

print("\nTEST PASSED: Combined evaluation report")
