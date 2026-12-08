
import json
from pathlib import Path

dataset_path = Path(__file__).parent / "automata_eval.json"

with dataset_path.open("r", encoding="utf-8") as file:
    dataset = json.load(file)

transcript_timestamps = {
    segment["timestamp"]
    for segment in dataset["transcript"]
}

expected_concepts = dataset["expected_concepts"]

assert len(expected_concepts) == 3

for concept in expected_concepts:
    assert concept["timestamp"] in transcript_timestamps, (
        f"Invalid expected timestamp: {concept['timestamp']}"
    )

concept_ids = [concept["concept_id"] for concept in expected_concepts]

assert len(concept_ids) == len(set(concept_ids)), (
    "Duplicate concept IDs found"
)

print("TEST PASSED: Evaluation dataset is valid.")
print(f"Transcript segments: {len(dataset['transcript'])}")
print(f"Expected concepts: {len(expected_concepts)}")
