
import numpy as np
from sentence_transformers import SentenceTransformer

from concept_examples import CONCEPT_EXAMPLES


MODEL_NAME = (
    "sentence-transformers/"
    "paraphrase-multilingual-MiniLM-L12-v2"
)

TEST_CASES = [
    ("מכונה חישובית עם מספר מוגבל של מצבים", "finite_automaton"),
    ("כלל הקובע לאיזה מצב עוברים בעקבות הקלט", "state_transition"),
    ("מצב שבו האוטומט מאשר את מילת הקלט", "accepting_state"),
    ("קבוצת הסימנים שמותר להזין לאוטומט", None),
    ("המצב שממנו מתחיל החישוב", None),
    ("מספר האותיות במילה", None),
    ("המרצה מסביר את מבנה הבחינה", None),
    ("הסטודנטים מגישים את התרגיל", None),
]

model = SentenceTransformer(MODEL_NAME)

concept_ids = list(CONCEPT_EXAMPLES)

all_examples = []
example_concept_ids = []

for concept_id, examples in CONCEPT_EXAMPLES.items():
    for example in examples:
        all_examples.append(example)
        example_concept_ids.append(concept_id)

example_vectors = model.encode(
    all_examples,
    normalize_embeddings=True,
)

phrase_vectors = model.encode(
    [phrase for phrase, _ in TEST_CASES],
    normalize_embeddings=True,
)

print("\nMULTI-DESCRIPTION MATCHING")
print("=" * 65)

results = []

for index, (phrase, expected) in enumerate(TEST_CASES):
    similarities = example_vectors @ phrase_vectors[index]

    concept_scores = {}

    for concept_id in concept_ids:
        matching_scores = [
            float(similarities[i])
            for i, candidate_id in enumerate(example_concept_ids)
            if candidate_id == concept_id
        ]

        concept_scores[concept_id] = max(matching_scores)

    ranked = sorted(
        concept_scores.items(),
        key=lambda item: item[1],
        reverse=True,
    )

    best_concept, best_score = ranked[0]

    results.append((expected, best_concept, best_score))

    print(f"\nPhrase: {phrase}")
    print(f"Expected: {expected}")

    for concept_id, score in ranked:
        print(f"  {concept_id}: {score:.4f}")

print("\nTHRESHOLD COMPARISON")
print("-" * 65)

for threshold in [0.40, 0.45, 0.50, 0.55, 0.60, 0.65, 0.70]:
    correct = 0
    false_matches = 0
    missed_matches = 0

    for expected, best_concept, best_score in results:
        predicted = (
            best_concept
            if best_score >= threshold
            else None
        )

        if predicted == expected:
            correct += 1

        if expected is None and predicted is not None:
            false_matches += 1

        if expected is not None and predicted is None:
            missed_matches += 1

    print(
        f"Threshold {threshold:.2f} | "
        f"Accuracy {correct / len(results) * 100:.2f}% | "
        f"False matches {false_matches} | "
        f"Missed matches {missed_matches}"
    )
