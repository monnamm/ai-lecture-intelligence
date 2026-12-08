
import json
import time
from pathlib import Path

from google.genai.errors import ServerError
from concept_judge import judge_concept


EVALUATION_DIR = Path(__file__).resolve().parent

DATASET_PATH = EVALUATION_DIR / "concept_benchmark.json"
RESULTS_PATH = EVALUATION_DIR / "concept_judge_results.json"

MAX_ATTEMPTS = 3


def judge_with_retry(phrase):
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            return judge_concept(phrase)

        except ServerError as error:
            if error.code not in (500, 502, 503, 504):
                raise

            if attempt == MAX_ATTEMPTS:
                raise

            wait_seconds = 2 ** attempt

            print(
                f"Temporary Gemini error ({error.code}). "
                f"Retrying in {wait_seconds} seconds...",
                flush=True,
            )

            time.sleep(wait_seconds)


with DATASET_PATH.open("r", encoding="utf-8") as file:
    dataset = json.load(file)

examples = dataset["examples"]

if RESULTS_PATH.exists():
    with RESULTS_PATH.open("r", encoding="utf-8") as file:
        results = json.load(file)
else:
    results = {}

print("\nGEMINI CONCEPT JUDGE — RESUMABLE EVALUATION")
print("=" * 65)

for index, example in enumerate(examples, start=1):
    phrase = example["text"]
    expected = example["expected_concept_id"]

    if phrase in results:
        print(f"Skipping completed example {index}", flush=True)
        continue

    print(
        f"\nEvaluating example {index}/{len(examples)}",
        flush=True,
    )

    try:
        predicted = judge_with_retry(phrase)

    except ServerError as error:
        print(
            f"Gemini unavailable ({error.code}). "
            "Progress saved. Run again later.",
            flush=True,
        )
        break

    results[phrase] = {
        "expected": expected,
        "predicted": predicted,
    }

    with RESULTS_PATH.open("w", encoding="utf-8") as file:
        json.dump(
            results,
            file,
            ensure_ascii=False,
            indent=2,
        )

    print(f"Expected: {expected}", flush=True)
    print(f"Predicted: {predicted}", flush=True)
    print(f"Correct: {predicted == expected}", flush=True)


correct = 0
false_matches = 0
missed_matches = 0
wrong_concepts = 0

for result in results.values():
    expected = result["expected"]
    predicted = result["predicted"]

    if predicted == expected:
        correct += 1
    elif expected is None:
        false_matches += 1
    elif predicted is None:
        missed_matches += 1
    else:
        wrong_concepts += 1


completed = len(results)
total = len(examples)

print("\nCURRENT RESULTS")
print("-" * 65)
print(f"Completed: {completed}/{total}")

if completed:
    print(f"Accuracy so far: {correct / completed * 100:.2f}%")

print(f"False matches: {false_matches}")
print(f"Missed matches: {missed_matches}")
print(f"Wrong concepts: {wrong_concepts}")

if completed == total:
    print("\nEvaluation complete!")
else:
    print("\nEvaluation incomplete. Run again to resume.")
