
import numpy as np
from sentence_transformers import SentenceTransformer

from concept_descriptions import CONCEPT_DESCRIPTIONS


MODELS = [
    "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
    "BAAI/bge-m3",
]

TEST_CASES = [
    ("מנגנון שינוי המצב באוטומט", "state_transition"),
    ("מודל בעל כמות מוגבלת של מצבים", "finite_automaton"),
    ("מצב שמסמן קבלה של מילה", "accepting_state"),
    ("מזג האוויר היום נעים", None),
    ("המרצה מדבר על ארוחת בוקר", None),
    ("הסטודנטים יצאו להפסקה", None),
    ("אלפבית הקלט של האוטומט", None),
    ("מצב התחלתי באוטומט", None),
]

THRESHOLDS = [0.40, 0.50, 0.55, 0.60, 0.65, 0.70]

concept_ids = list(CONCEPT_DESCRIPTIONS)
descriptions = list(CONCEPT_DESCRIPTIONS.values())
phrases = [phrase for phrase, _ in TEST_CASES]


for model_name in MODELS:
    print(f"\nMODEL: {model_name}", flush=True)
    print("=" * 65)

    model = SentenceTransformer(model_name)

    description_vectors = model.encode(
        descriptions,
        normalize_embeddings=True,
    )

    phrase_vectors = model.encode(
        phrases,
        normalize_embeddings=True,
    )

    similarities = phrase_vectors @ description_vectors.T

    for threshold in THRESHOLDS:
        correct = 0
        false_matches = 0

        for index, (_, expected) in enumerate(TEST_CASES):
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

        accuracy = correct / len(TEST_CASES)

        print(
            f"Threshold {threshold:.2f} | "
            f"Accuracy {accuracy * 100:6.2f}% | "
            f"False matches {false_matches}"
        )

    print("\nIndividual best matches:")

    for index, (phrase, expected) in enumerate(TEST_CASES):
        scores = similarities[index]
        best_index = int(np.argmax(scores))

        print(
            f"{phrase} | "
            f"Expected: {expected} | "
            f"Best: {concept_ids[best_index]} | "
            f"Score: {float(scores[best_index]):.4f}"
        )

    del model
