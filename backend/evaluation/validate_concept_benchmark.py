
import json
from pathlib import Path

from concept_examples import CONCEPT_EXAMPLES


DATASET_PATH = (
    Path(__file__).resolve().parent
    / "concept_benchmark.json"
)

with DATASET_PATH.open("r", encoding="utf-8") as file:
    dataset = json.load(file)

examples = dataset["examples"]
valid_concepts = set(CONCEPT_EXAMPLES)

assert dataset["language"] == "he"
assert len(examples) > 0

seen_phrases = set()

for index, example in enumerate(examples, start=1):
    phrase = example["text"]
    expected = example["expected_concept_id"]

    assert isinstance(phrase, str) and phrase.strip(), (
        f"Invalid phrase at example {index}"
    )

    assert phrase not in seen_phrases, (
        f"Duplicate phrase at example {index}"
    )

    assert expected is None or expected in valid_concepts, (
        f"Unknown concept at example {index}: {expected}"
    )

    seen_phrases.add(phrase)

positive = sum(
    example["expected_concept_id"] is not None
    for example in examples
)

negative = len(examples) - positive

print("Concept benchmark validation passed.")
print(f"Total examples: {len(examples)}")
print(f"Positive examples: {positive}")
print(f"Negative examples: {negative}")
print(f"Valid concepts: {sorted(valid_concepts)}")
