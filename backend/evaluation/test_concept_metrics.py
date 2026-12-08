
from evaluate_concepts import evaluate_concepts


expected = [
    {"concept_id": "finite_automaton"},
    {"concept_id": "state_transition"},
    {"concept_id": "accepting_state"},
]

predicted = [
    {"concept_id": "finite_automaton"},
    {"concept_id": "state_transition"},
    {"concept_id": "unmatched_2"},
]

report = evaluate_concepts(expected, predicted)

print("\nCONCEPT EVALUATION REPORT")
print("-" * 50)

for key, value in report.items():
    print(f"{key}: {value}")

assert report["true_positives"] == 2
assert report["false_positives"] == 1
assert report["false_negatives"] == 1

assert abs(report["precision"] - 2 / 3) < 1e-9
assert abs(report["recall"] - 2 / 3) < 1e-9
assert abs(report["f1"] - 2 / 3) < 1e-9

print("\nTEST PASSED")
