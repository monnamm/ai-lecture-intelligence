
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from evaluation.concept_resolver import resolve_concept


TEST_CASES = [
    ("אוטומט סופי", "finite_automaton"),
    ("פונקציית מעברים", "state_transition"),
    ("מצב מקבל", "accepting_state"),
    ("מכונת מצבים שמזהה מילים בשפה", "finite_automaton"),
    ("חוק שמכתיב את שינוי המצב", "state_transition"),
    ("אורך המילה הנבדקת", None),
]

correct = 0

print("\nCONCEPT RESOLVER TEST")
print("=" * 60)

for phrase, expected in TEST_CASES:
    result = resolve_concept(phrase)
    predicted = result["concept_id"]

    if predicted == expected:
        correct += 1

    print(f"\nPhrase: {phrase}")
    print(f"Expected: {expected}")
    print(f"Predicted: {predicted}")
    print(f"Method: {result['method']}")
    print(f"Correct: {predicted == expected}")

print("\nFINAL RESULTS")
print("-" * 60)
print(f"Correct: {correct}/{len(TEST_CASES)}")
print(f"Accuracy: {correct / len(TEST_CASES) * 100:.2f}%")
