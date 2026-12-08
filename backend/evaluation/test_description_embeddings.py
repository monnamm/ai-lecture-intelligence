
import numpy as np
from sentence_transformers import SentenceTransformer

from concept_descriptions import CONCEPT_DESCRIPTIONS


MODEL_NAME = (
    "sentence-transformers/"
    "paraphrase-multilingual-MiniLM-L12-v2"
)

test_cases = [
    ("מנגנון שינוי המצב באוטומט", "state_transition"),
    ("מודל בעל כמות מוגבלת של מצבים", "finite_automaton"),
    ("מצב שמסמן קבלה של מילה", "accepting_state"),
    ("מזג האוויר היום נעים", None),
    ("המרצה מדבר על ארוחת בוקר", None),
    ("הסטודנטים יצאו להפסקה", None),
    ("אלפבית הקלט של האוטומט", None),
    ("מצב התחלתי באוטומט", None),
]

model = SentenceTransformer(MODEL_NAME)

concept_ids = list(CONCEPT_DESCRIPTIONS)
descriptions = list(CONCEPT_DESCRIPTIONS.values())

description_vectors = model.encode(
    descriptions,
    normalize_embeddings=True,
)

phrases = [phrase for phrase, _ in test_cases]

phrase_vectors = model.encode(
    phrases,
    normalize_embeddings=True,
)

similarities = phrase_vectors @ description_vectors.T

print("\nDESCRIPTION-BASED MATCHING")
print("-" * 65)

for index, (phrase, expected) in enumerate(test_cases):
    scores = similarities[index]

    best_index = int(np.argmax(scores))
    predicted = concept_ids[best_index]
    score = float(scores[best_index])

    print(f"\nPhrase: {phrase}")
    print(f"Expected: {expected}")
    print(f"Best match: {predicted}")
    print(f"Similarity: {score:.4f}")

print("\nTHRESHOLD COMPARISON")
print("-" * 65)

for threshold in [0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70]:
    correct = 0
    false_matches = 0

    for index, (_, expected) in enumerate(test_cases):
        scores = similarities[index]
        best_index = int(np.argmax(scores))
        best_score = float(scores[best_index])

        predicted = (
            concept_ids[best_index]
            if best_score >= threshold
            else None
        )

        if predicted == expected:
            correct += 1

        if expected is None and predicted is not None:
            false_matches += 1

    accuracy = correct / len(test_cases)

    print(
        f"Threshold: {threshold:.2f} | "
        f"Accuracy: {accuracy * 100:6.2f}% | "
        f"False matches: {false_matches}"
    )
