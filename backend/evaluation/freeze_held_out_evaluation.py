
import json
import hashlib
import os

from pathlib import Path
from datetime import datetime, timezone
from math import comb

from dotenv import load_dotenv

from evaluation.test_experimental_topic_grouping import (
    prepare_dataset,
)

from lecture_topic_grouper_experimental import (
    build_experimental_grouping_prompt,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

DATASET_DIR = (
    BACKEND_DIR
    / "evaluation"
    / "held_out_datasets"
)

MANIFEST_PATH = (
    DATASET_DIR
    / "frozen_evaluation_manifest.json"
)

CONFIGURATIONS = (
    "v1_baseline",
    "v3_timestamp_hidden",
)

EXPECTED_MODEL = "gemini-3.5-flash-lite"

EXPECTED_PROMPTS = {
    "computational_biology.json": {
        "v1_baseline":
            "674df1a9caa8977ee030b35d3283661d0300ce87719340802e4126ea2f429924",
        "v3_timestamp_hidden":
            "a9c9934881a482f721a4631a29ae965c4c47dcbaab4fafa92d80308cfff8d553",
    },

    "economics.json": {
        "v1_baseline":
            "bb9dc8fca0fec56a4d300e01379b1ce276ebb4aa19cf8ae483e54b15bf8623f2",
        "v3_timestamp_hidden":
            "79d2c4e287e8ec6c3fba1333bf67dab62fc48bc9a022314b98fb0aa2ec4cc3b1",
    },

    "cognitive_neuroscience.json": {
        "v1_baseline":
            "c8f2090109c1ca88a5595c6cfb3d5aa6bfbb84f09d622febc60a672674ee83e1",
        "v3_timestamp_hidden":
            "c8f079686b208e9394fdcb319d1ce62757519f4ffedccc18d78bd0bbbcbaa762",
    },
}

SOURCE_FILES = (
    "lecture_topic_grouper.py",
    "lecture_topic_grouper_experimental.py",
    "lecture_summariser.py",
    "evaluation/test_experimental_topic_grouping.py",
    "evaluation/evaluate_topic_grouping.py",
    "evaluation/test_topic_grouping_reproducibility.py",
    "evaluation/freeze_held_out_evaluation.py",
)

ACCEPTANCE_CRITERIA = {
    "required_successful_experiments": 6,
    "required_concept_retention": 1.0,
    "maximum_missing_concepts": 0,
    "maximum_duplicate_concepts": 0,
    "maximum_modified_records": 0,
    "minimum_candidate_mean_f1": 0.90,
    "minimum_candidate_subject_f1": 0.80,
    "maximum_mean_degradation_pp": 5.0,
    "maximum_subject_degradation_pp": 10.0,
}


def hash_bytes(content):

    return hashlib.sha256(content).hexdigest()


def hash_file(path):

    return hash_bytes(path.read_bytes())


def hash_prompt(prompt):

    return hash_bytes(
        prompt.encode("utf-8")
    )


def build_manifest():

    load_dotenv(BACKEND_DIR / ".env")

    model = os.getenv("GEMINI_MODEL")

    if model != EXPECTED_MODEL:

        raise ValueError(
            f"Expected model {EXPECTED_MODEL}, "
            f"found {model!r}"
        )

    manifest = {
        "experiment_type":
            "frozen_held_out_topic_grouping",

        "manifest_version": 1,

        "model": model,

        "configurations": list(CONFIGURATIONS),

        "acceptance_criteria":
            ACCEPTANCE_CRITERIA.copy(),

        "datasets": [],

        "source_file_hashes": {},

        "evaluation_policy": {
            "runs_per_configuration_per_dataset": 1,
            "selection_policy":
                "first_successful_validated_result",
            "preserve_failed_attempts": True,
            "allow_prompt_tuning_after_results": False,
            "allow_reference_changes_after_results": False,
            "allow_dataset_changes_after_results": False,
        },
    }

    total_concepts = 0
    total_pairs = 0
    total_positive_pairs = 0

    print("FROZEN HELD-OUT EVALUATION")
    print("=" * 60)

    for filename, expected_hashes in (
        EXPECTED_PROMPTS.items()
    ):

        path = DATASET_DIR / filename

        dataset = prepare_dataset(path)

        index = dataset["concept_index"]

        sections = dataset["reference"]["sections"]

        assert len(index) == 12
        assert len(sections) == 3

        assert all(
            len(section["concepts"]) == 4
            for section in sections
        )

        pairs = comb(len(index), 2)

        positive_pairs = sum(
            comb(len(section["concepts"]), 2)
            for section in sections
        )

        entry = {
            "dataset_name": dataset["dataset_name"],
            "dataset_type": dataset["dataset_type"],
            "subject": dataset["subject"],

            "dataset_path": str(
                path.relative_to(BACKEND_DIR)
            ),

            "dataset_sha256": hash_file(path),

            "concept_count": len(index),

            "reference_section_count": len(sections),

            "reference_pairs": pairs,

            "positive_reference_pairs": positive_pairs,

            "negative_reference_pairs":
                pairs - positive_pairs,

            "prompts": {},
        }

        print(f"\n{dataset['subject']}")
        print("-" * 60)

        for configuration in CONFIGURATIONS:

            prompt = build_experimental_grouping_prompt(
                index,
                configuration,
            )

            fingerprint = hash_prompt(prompt)

            expected = expected_hashes[configuration]

            if fingerprint != expected:

                raise ValueError(
                    "Prompt fingerprint changed: "
                    f"{filename} / {configuration}"
                )

            entry["prompts"][configuration] = {
                "sha256": fingerprint,
                "characters": len(prompt),
            }

            print(
                f"[PASS] {configuration} "
                "matches validated fingerprint"
            )

        manifest["datasets"].append(entry)

        total_concepts += len(index)
        total_pairs += pairs
        total_positive_pairs += positive_pairs

        print("[PASS] Dataset fingerprint recorded")

    print("\nSOURCE FILE VALIDATION")
    print("=" * 60)

    for relative_path in SOURCE_FILES:

        path = BACKEND_DIR / relative_path

        if not path.is_file():

            raise FileNotFoundError(path)

        manifest["source_file_hashes"][
            relative_path
        ] = hash_file(path)

        print(f"[PASS] {relative_path}")

    manifest["totals"] = {
        "datasets": len(manifest["datasets"]),

        "unique_concepts": total_concepts,

        "reference_pairs": total_pairs,

        "positive_reference_pairs":
            total_positive_pairs,

        "negative_reference_pairs":
            total_pairs - total_positive_pairs,

        "planned_experiments":
            len(manifest["datasets"])
            * len(CONFIGURATIONS),

        "concept_instances":
            total_concepts * len(CONFIGURATIONS),

        "evaluated_pairs":
            total_pairs * len(CONFIGURATIONS),
    }

    assert total_concepts == 36
    assert total_pairs == 198
    assert total_positive_pairs == 54

    assert manifest["totals"][
        "planned_experiments"
    ] == 6

    assert manifest["totals"][
        "evaluated_pairs"
    ] == 396

    return manifest


def freeze_or_verify():

    current = build_manifest()

    if MANIFEST_PATH.exists():

        frozen = json.loads(
            MANIFEST_PATH.read_text(
                encoding="utf-8"
            )
        )

        comparable = {
            key: value
            for key, value in frozen.items()
            if key != "frozen_at"
        }

        if comparable != current:

            raise ValueError(
                "Frozen evaluation inputs changed. "
                "Do not overwrite the original manifest."
            )

        print(
            "\n[PASS] Existing frozen manifest verified"
        )

        return frozen

    current["frozen_at"] = datetime.now(
        timezone.utc
    ).isoformat()

    # Exclusive creation prevents accidental overwrite.

    with MANIFEST_PATH.open(
        "x",
        encoding="utf-8",
    ) as file:

        json.dump(
            current,
            file,
            ensure_ascii=False,
            indent=2,
        )

    print("\n[PASS] New frozen manifest created")

    return current


def main():

    manifest = freeze_or_verify()

    print("\nFROZEN ACCEPTANCE CRITERIA")
    print("=" * 60)

    for name, value in (
        manifest["acceptance_criteria"].items()
    ):

        print(f"{name}: {value}")

    print("\nFROZEN EXPERIMENT PLAN")
    print("=" * 60)

    for name, value in manifest["totals"].items():

        print(f"{name}: {value}")

    print("\nModel:", manifest["model"])

    print("Frozen at:", manifest["frozen_at"])

    print("API requests: 0")

    print("\nManifest:")
    print(MANIFEST_PATH)

    print(
        "\nManifest SHA-256:",
        hash_file(MANIFEST_PATH),
    )

    print(
        "\nHeld-out evaluation freeze verified successfully."
    )


if __name__ == "__main__":
    main()
