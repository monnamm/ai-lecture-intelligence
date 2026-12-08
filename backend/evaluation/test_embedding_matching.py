
from embedding_matcher import EmbeddingConceptMatcher


test_cases = [
    ("מנגנון שינוי המצב באוטומט", "state_transition"),
    ("מודל בעל כמות מוגבלת של מצבים", "finite_automaton"),
    ("מצב שמסמן קבלה של מילה", "accepting_state"),
]

matcher = EmbeddingConceptMatcher(threshold=0.65)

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
    print(f"Similarity: {result['score']:.4f}")

accuracy = correct / len(test_cases)

print(f"\nEmbedding matching accuracy: {accuracy * 100:.2f}%")
