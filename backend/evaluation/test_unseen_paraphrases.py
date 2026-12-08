
from concept_matcher import match_concept

test_cases = [
    {
        "phrase": "מנגנון שינוי המצב באוטומט",
        "expected": "state_transition",
    },
    {
        "phrase": "מודל בעל כמות מוגבלת של מצבים",
        "expected": "finite_automaton",
    },
    {
        "phrase": "מצב שמסמן קבלה של מילה",
        "expected": "accepting_state",
    },
]

matched = 0

for case in test_cases:
    prediction = match_concept(case["phrase"])
    correct = prediction == case["expected"]

    if correct:
        matched += 1

    print(f"\nPhrase: {case['phrase']}")
    print(f"Expected: {case['expected']}")
    print(f"Predicted: {prediction}")
    print(f"Correct: {correct}")

accuracy = matched / len(test_cases)

print(f"\nUnseen paraphrase accuracy: {accuracy * 100:.2f}%")
