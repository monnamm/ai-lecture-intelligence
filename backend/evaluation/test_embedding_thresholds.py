
from embedding_matcher import EmbeddingConceptMatcher

test_cases = [
    # Positive examples
    ("מנגנון שינוי המצב באוטומט", "state_transition"),
    ("מודל בעל כמות מוגבלת של מצבים", "finite_automaton"),
    ("מצב שמסמן קבלה של מילה", "accepting_state"),

    # Negative examples
    ("מזג האוויר היום נעים", None),
    ("המרצה מדבר על ארוחת בוקר", None),
    ("הסטודנטים יצאו להפסקה", None),

    # Related to automata, but not one of our labelled concepts
    ("אלפבית הקלט של האוטומט", None),
    ("מצב התחלתי באוטומט", None),
]

matcher = EmbeddingConceptMatcher(threshold=0.0)

# Encode once, then evaluate multiple thresholds.
results = []

for phrase, expected in test_cases:
    result = matcher.match(phrase)
    results.append({
        "phrase": phrase,
        "expected": expected,
        "best_match": result["concept_id"],
        "similarity": result["score"],
    })

thresholds = [0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70]

print("\nTHRESHOLD COMPARISON")
print("-" * 55)

for threshold in thresholds:
    correct = 0
    false_matches = 0

    for item in results:
        predicted = (
            item["best_match"]
            if item["similarity"] >= threshold
            else None
        )

        if predicted == item["expected"]:
            correct += 1

        if item["expected"] is None and predicted is not None:
            false_matches += 1

    accuracy = correct / len(results)

    print(
        f"Threshold: {threshold:.2f} | "
        f"Accuracy: {accuracy * 100:6.2f}% | "
        f"False matches: {false_matches}"
    )

print("\nINDIVIDUAL SIMILARITY SCORES")
print("-" * 55)

for item in results:
    print(
        f"{item['phrase']} | "
        f"Expected: {item['expected']} | "
        f"Best: {item['best_match']} | "
        f"Score: {item['similarity']:.4f}"
    )
