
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

phrase_vectors = model.encode(
    [phrase for phrase, _ in test_cases],
    normalize_embeddings=True,
)

similarities = phrase_vectors @ description_vectors.T

print("\nSIMILARITY MARGIN ANALYSIS")
print("-" * 65)

for index, (phrase, expected) in enumerate(test_cases):
    scores = similarities[index]

    ranked_indices = np.argsort(scores)[::-1]

    best_index = int(ranked_indices[0])
    second_index = int(ranked_indices[1])

    best_score = float(scores[best_index])
    second_score = float(scores[second_index])

    margin = best_score - second_score

    print(f"\nPhrase: {phrase}")
    print(f"Expected: {expected}")
    print(f"Best: {concept_ids[best_index]} ({best_score:.4f})")
    print(f"Second: {concept_ids[second_index]} ({second_score:.4f})")
    print(f"Margin: {margin:.4f}")
