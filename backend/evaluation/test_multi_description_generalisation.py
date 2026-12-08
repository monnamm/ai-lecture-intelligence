
import numpy as np
from sentence_transformers import SentenceTransformer

from concept_examples import CONCEPT_EXAMPLES


MODEL_NAME = (
    "sentence-transformers/"
    "paraphrase-multilingual-MiniLM-L12-v2"
)

THRESHOLD = 0.60

TEST_CASES = [
    # Positive examples
    ("מערכת עם אוסף מצבים סופי", "finite_automaton"),
    ("מכונת מצבים שמזהה מילים בשפה", "finite_automaton"),
    ("המעבר למצב הבא תלוי באות שנקראה", "state_transition"),
    ("חוק שמכתיב את שינוי המצב", "state_transition"),
    ("נקודת סיום שמייצגת קבלת הקלט", "accepting_state"),
    ("המצב שאליו מגיעים כאשר המילה מתקבלת", "accepting_state"),

    # Negative examples
    ("הסימנים שמהם מורכבות מילות הקלט", None),
    ("המצב הראשון שבו מתחילה הריצה", None),
    ("אורך המילה הנבדקת", None),
    ("קבוצת כל המצבים האפשריים", None),
    ("המרצה מציג דוגמה על הלוח", None),
    ("הבחינה תתקיים בשבוע הבא", None),
]

model = SentenceTransformer(MODEL_NAME)

examples = []
example_concept_ids = []

for concept_id, phrases in CONCEPT_EXAMPLES.items():
    for phrase in phrases:
        examples.append(phrase)
        example_concept_ids.append(concept_id)

example_vectors = model.encode(
    examples,
    normalize_embeddings=True,
)

correct = 0
false_matches = 0
missed_matches = 0
wrong_concepts = 0

print("\nMULTI-DESCRIPTION GENERALISATION TEST")
print("=" * 65)

for phrase, expected in TEST_CASES:
    phrase_vector = model.encode(
        [phrase],
        normalize_embeddings=True,
    )[0]

    similarities = example_vectors @ phrase_vector

    best_index = int(np.argmax(similarities))
    best_score = float(similarities[best_index])

    predicted = (
        example_concept_ids[best_index]
        if best_score >= THRESHOLD
        else None
    )

    if predicted == expected:
        correct += 1
    elif expected is None:
        false_matches += 1
    elif predicted is None:
        missed_matches += 1
    else:
        wrong_concepts += 1

    print(f"\nPhrase: {phrase}")
    print(f"Expected: {expected}")
    print(f"Predicted: {predicted}")
    print(f"Similarity: {best_score:.4f}")
    print(f"Correct: {predicted == expected}")

total = len(TEST_CASES)

print("\nFINAL RESULTS")
print("-" * 65)
print(f"Accuracy: {correct / total * 100:.2f}%")
print(f"Correct: {correct}/{total}")
print(f"False matches: {false_matches}")
print(f"Missed matches: {missed_matches}")
print(f"Wrong concepts: {wrong_concepts}")
