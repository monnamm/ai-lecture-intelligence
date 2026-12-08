
from hybrid_matcher import HybridConceptMatcher


test_cases = [
    ("אוטומט סופי", "finite_automaton"),
    ("פונקציית מעברים", "state_transition"),
    ("מצב מקבל", "accepting_state"),
    ("מנגנון שינוי המצב באוטומט", "state_transition"),
    ("מודל בעל כמות מוגבלת של מצבים", "finite_automaton"),
    ("מצב שמסמן קבלה של מילה", "accepting_state"),
    ("אלפבית הקלט של האוטומט", None),
    ("מצב התחלתי באוטומט", None),
]

matcher = HybridConceptMatcher(threshold=0.60)

correct = 0

for phrase, expected in test_cases:
    result = matcher.match(phrase)
    predicted = result["concept_id"]

    if predicted == expected:
        correct += 1

    print(f"\nPhrase: {phrase}")
    print(f"Expected: {expected}")
    print(f"Predicted: {predicted}")
    print(f"Method: {result['method']}")
    print(f"Score: {result['score']:.4f}")

accuracy = correct / len(test_cases)

print(f"\nHybrid matching accuracy: {accuracy * 100:.2f}%")
