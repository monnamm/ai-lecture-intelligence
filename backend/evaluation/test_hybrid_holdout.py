
from hybrid_matcher import HybridConceptMatcher


# New examples not used during threshold selection.
TEST_CASES = [
    # Positive examples
    ("מכונה חישובית עם מספר מוגבל של מצבים", "finite_automaton"),
    ("כלל הקובע לאיזה מצב עוברים בעקבות הקלט", "state_transition"),
    ("מצב שבו האוטומט מאשר את מילת הקלט", "accepting_state"),

    # Negative examples
    ("קבוצת הסימנים שמותר להזין לאוטומט", None),
    ("המצב שממנו מתחיל החישוב", None),
    ("מספר האותיות במילה", None),
    ("המרצה מסביר את מבנה הבחינה", None),
    ("הסטודנטים מגישים את התרגיל", None),
]

matcher = HybridConceptMatcher(threshold=0.60)

correct = 0
false_matches = 0
missed_matches = 0

print("\nHYBRID MATCHER — HOLDOUT EVALUATION")
print("-" * 65)

for phrase, expected in TEST_CASES:
    result = matcher.match(phrase)
    predicted = result["concept_id"]

    is_correct = predicted == expected

    if is_correct:
        correct += 1

    if expected is None and predicted is not None:
        false_matches += 1

    if expected is not None and predicted is None:
        missed_matches += 1

    print(f"\nPhrase: {phrase}")
    print(f"Expected: {expected}")
    print(f"Predicted: {predicted}")
    print(f"Method: {result['method']}")
    print(f"Score: {result['score']:.4f}")
    print(f"Correct: {is_correct}")

accuracy = correct / len(TEST_CASES)

print("\nFINAL RESULTS")
print("-" * 65)
print(f"Accuracy: {accuracy * 100:.2f}%")
print(f"Correct: {correct}/{len(TEST_CASES)}")
print(f"False matches: {false_matches}")
print(f"Missed matches: {missed_matches}")
