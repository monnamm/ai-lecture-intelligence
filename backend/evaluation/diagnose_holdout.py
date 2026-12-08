
import numpy as np
from sentence_transformers import SentenceTransformer

from concept_descriptions import CONCEPT_DESCRIPTIONS


MODEL_NAME = (
    "sentence-transformers/"
    "paraphrase-multilingual-MiniLM-L12-v2"
)

TEST_CASES = [
    (
        "מכונה חישובית עם מספר מוגבל של מצבים",
        "finite_automaton",
    ),
    (
        "כלל הקובע לאיזה מצב עוברים בעקבות הקלט",
        "state_transition",
    ),
]

model = SentenceTransformer(MODEL_NAME)

concept_ids = list(CONCEPT_DESCRIPTIONS)

description_vectors = model.encode(
    list(CONCEPT_DESCRIPTIONS.values()),
    normalize_embeddings=True,
)

print("\nMISSED CONCEPT DIAGNOSIS")
print("=" * 60)

for phrase, expected in TEST_CASES:
    phrase_vector = model.encode(
        [phrase],
        normalize_embeddings=True,
    )[0]

    similarities = description_vectors @ phrase_vector

    ranked_indices = np.argsort(similarities)[::-1]

    print(f"\nPhrase: {phrase}")
    print(f"Expected: {expected}")

    for index in ranked_indices:
        concept_id = concept_ids[index]
        score = float(similarities[index])

        marker = " <-- EXPECTED" if concept_id == expected else ""

        print(f"  {concept_id}: {score:.4f}{marker}")

    best_index = int(ranked_indices[0])

    print(
        "Correct top match:",
        concept_ids[best_index] == expected,
    )
