
import json
import hashlib
import os

from pathlib import Path
from datetime import datetime, timezone
from collections import Counter

from dotenv import load_dotenv

from evaluation.generate_noise_datasets import (
    validate_variant,
)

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
    / "robustness_datasets"
    / "noise"
)

SOURCE_MANIFEST_PATH = DATASET_DIR / "manifest.json"

FROZEN_MANIFEST_PATH = (
    DATASET_DIR
    / "frozen_evaluation_manifest.json"
)

EXPECTED_SOURCE_MANIFEST_SHA256 = (
    "6bb9bdcff95b971e72b99251f2d8123843"
    "b5789caf988082416462831ec6b065"
)

EXPECTED_MODEL = "gemini-3.5-flash-lite"

CONFIGURATIONS = (
    "v1_baseline",
    "v3_timestamp_hidden",
)

ACCEPTANCE_CRITERIA = {
    "required_successful_experiments": 60,
    "required_concept_retention": 1.0,
    "maximum_missing_concepts": 0,
    "maximum_unknown_concepts": 0,
    "maximum_duplicate_concepts": 0,
    "maximum_modified_records": 0,
    "minimum_candidate_mean_f1_by_noise_level": {
        "clean": 0.95,
        "light": 0.90,
        "moderate": 0.85,
        "heavy": 0.80,
    },
    "maximum_candidate_degradation_pp_by_noise_level": 5.0,
}

SOURCE_FILES = (
    "lecture_topic_grouper.py",
    "lecture_topic_grouper_experimental.py",
    "lecture_summariser.py",
    "evaluation/noise_perturbation.py",
    "evaluation/test_noise_perturbation.py",
    "evaluation/generate_noise_datasets.py",
    "evaluation/inspect_noise_quality.py",
    "evaluation/test_experimental_topic_grouping.py",
    "evaluation/evaluate_topic_grouping.py",
    "evaluation/test_topic_grouping_reproducibility.py",
    "evaluation/freeze_noise_evaluation.py",
)


def load_json(path):

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def hash_bytes(data):

    return hashlib.sha256(data).hexdigest()


def hash_file(path):

    return hash_bytes(path.read_bytes())


def hash_prompt(prompt):

    return hash_bytes(
        prompt.encode("utf-8")
    )


def verify_model():

    load_dotenv(
        BACKEND_DIR / ".env"
    )

    model = os.getenv("GEMINI_MODEL")

    if model != EXPECTED_MODEL:

        raise RuntimeError(
            f"Expected model {EXPECTED_MODEL}, "
            f"received {model}"
        )

    return model


def verify_source_manifest():

    actual_hash = hash_file(
        SOURCE_MANIFEST_PATH
    )

    if actual_hash != (
        EXPECTED_SOURCE_MANIFEST_SHA256
    ):

        raise RuntimeError(
            "Source noise manifest fingerprint changed."
        )

    manifest = load_json(
        SOURCE_MANIFEST_PATH
    )

    assert manifest["variant_count"] == 30

    assert manifest["total_noise_operations"] == 864

    assert manifest["planned_experiments"] == 60

    assert manifest["planned_concept_instances"] == 560

    assert manifest["planned_evaluated_pairs"] == 2340

    return manifest


def freeze_dataset(entry):

    source_path = (
        BACKEND_DIR / entry["source_path"]
    )

    variant_path = (
        BACKEND_DIR / entry["variant_path"]
    )

    assert hash_file(source_path) == (
        entry["source_sha256"]
    )

    assert hash_file(variant_path) == (
        entry["variant_sha256"]
    )

    original = load_json(source_path)

    variant = load_json(variant_path)

    validation = validate_variant(
        original,
        variant,
    )

    assert validation == entry["validation"]

    prepared = prepare_dataset(
        variant_path
    )

    assert prepared["dataset_name"] == (
        entry["dataset_name"]
    )

    assert prepared["subject"] == (
        entry["subject"]
    )

    concept_index = prepared["concept_index"]

    concept_count = len(concept_index)

    assert concept_count == (
        validation["concept_count"]
    )

    reference_pairs = (
        concept_count
        * (concept_count - 1)
        // 2
    )

    assert reference_pairs == (
        validation["preserved_pair_relationships"]
    )

    prompts = {}

    for configuration in CONFIGURATIONS:

        prompt = build_experimental_grouping_prompt(
            concept_index,
            configuration,
        )

        prompts[configuration] = {
            "sha256": hash_prompt(prompt),
            "characters": len(prompt),
        }

        print(
            f"[PASS] {entry['dataset_name']} | "
            f"{configuration} | "
            f"{len(prompt)} characters"
        )

    return {
        "dataset_key": entry["dataset_key"],
        "dataset_name": entry["dataset_name"],
        "subject": entry["subject"],
        "dataset_type": prepared["dataset_type"],
        "noise_level": entry["noise_level"],
        "seed": entry["seed"],
        "target_noise_rate": entry["target_noise_rate"],
        "realised_noise_rate": entry["realised_noise_rate"],
        "source_path": entry["source_path"],
        "source_sha256": entry["source_sha256"],
        "dataset_path": entry["variant_path"],
        "dataset_sha256": entry["variant_sha256"],
        "concept_count": concept_count,
        "reference_pairs": reference_pairs,
        "applied_operations": entry["applied_operations"],
        "prompts": prompts,
    }


def freeze_source_files():

    fingerprints = {}

    print("\nSOURCE FILE FINGERPRINTS")

    print("=" * 60)

    for filename in SOURCE_FILES:

        path = BACKEND_DIR / filename

        assert path.is_file(), filename

        fingerprints[filename] = hash_file(path)

        print(f"[PASS] {filename}")

    return fingerprints


def build_manifest():

    model = verify_model()

    source_manifest = verify_source_manifest()

    entries = []

    print("\nDATASET AND PROMPT VALIDATION")

    print("=" * 60)

    for entry in source_manifest["datasets"]:

        entries.append(
            freeze_dataset(entry)
        )

    assert len(entries) == 30

    assert len({
        entry["dataset_name"]
        for entry in entries
    }) == 30

    level_counts = Counter(
        entry["noise_level"]
        for entry in entries
    )

    assert dict(level_counts) == {
        "clean": 3,
        "light": 9,
        "moderate": 9,
        "heavy": 9,
    }

    subject_counts = Counter(
        entry["subject"]
        for entry in entries
    )

    assert len(subject_counts) == 3

    assert all(
        count == 10
        for count in subject_counts.values()
    )

    total_concepts = sum(
        entry["concept_count"]
        for entry in entries
    )

    total_pairs = sum(
        entry["reference_pairs"]
        for entry in entries
    )

    total_operations = sum(
        entry["applied_operations"]
        for entry in entries
    )

    assert total_concepts == 280

    assert total_pairs == 1170

    assert total_operations == 864

    prompt_count = sum(
        len(entry["prompts"])
        for entry in entries
    )

    assert prompt_count == 60

    source_file_hashes = freeze_source_files()

    return {
        "experiment_type":
            "frozen_explanation_noise_robustness",

        "manifest_version": 1,

        "model": model,

        "configurations": list(CONFIGURATIONS),

        "source_manifest_path": str(
            SOURCE_MANIFEST_PATH.relative_to(
                BACKEND_DIR
            )
        ),

        "source_manifest_sha256":
            EXPECTED_SOURCE_MANIFEST_SHA256,

        "acceptance_criteria":
            ACCEPTANCE_CRITERIA,

        "datasets": entries,

        "source_file_hashes":
            source_file_hashes,

        "qualitative_review": {
            "status":
                "accepted_for_topic_grouping_evaluation",

            "review_seed": 42,

            "sampled_variants": 9,

            "reviewed_explanations": 27,

            "selection_method":
                "risk_based_character_corruption",

            "transposition_fallback_deletions": 0,

            "benchmark_changes_required": False,

            "independent_expert_review": False,

            "full_semantic_equivalence_established": False,
        },

        "evaluation_policy": {
            "runs_per_configuration_per_dataset": 1,

            "selection_policy":
                "first_successful_validated_result",

            "preserve_failed_attempts": True,

            "fresh_clean_control_evaluations": True,

            "mean_f1_definition":
                "arithmetic_mean_of_experiment_pairwise_f1",

            "compare_configurations_on_identical_inputs": True,

            "no_dataset_prompt_or_reference_changes_after_results":
                True,

            "no_acceptance_threshold_changes_after_results":
                True,
        },

        "totals": {
            "subjects": 3,

            "benchmark_variants": 30,

            "variants_by_noise_level":
                dict(level_counts),

            "unique_source_concepts": 28,

            "dataset_concept_instances":
                total_concepts,

            "preserved_reference_pairs":
                total_pairs,

            "noise_operations":
                total_operations,

            "planned_experiments":
                prompt_count,

            "planned_concept_instances":
                total_concepts * len(CONFIGURATIONS),

            "planned_evaluated_pairs":
                total_pairs * len(CONFIGURATIONS),
        },

        "limitations": [
            "Simulated explanation-level noise is not "
            "a measured Panopto transcription error rate.",

            "Concept names and timestamps remain clean.",

            "Noise levels are not cumulative.",

            "Reference partitions are inherited from "
            "authored development benchmarks.",

            "Qualitative review used a targeted sample, "
            "not independent expert annotation.",

            "Repeated seeds are correlated variants "
            "of the same underlying concepts.",

            "One successful run per configuration "
            "and variant does not measure run-to-run variance.",

            "The model identifier is recorded but does "
            "not guarantee immutable provider weights.",

            "Acceptance thresholds are project-specific "
            "engineering criteria.",
        ],

        "production_configuration_selected": False,
    }


def freeze_or_verify():

    current = build_manifest()

    if FROZEN_MANIFEST_PATH.exists():

        existing = load_json(
            FROZEN_MANIFEST_PATH
        )

        comparison = dict(existing)

        frozen_at = comparison.pop(
            "frozen_at",
            None,
        )

        assert frozen_at is not None

        if comparison != current:

            changed_keys = sorted(
                key
                for key in (
                    set(comparison) | set(current)
                )
                if comparison.get(key) != current.get(key)
            )

            raise RuntimeError(
                "Frozen evaluation differs in: "
                + ", ".join(changed_keys)
            )

        print(
            "\n[PASS] Existing frozen manifest verified"
        )

        return existing

    current["frozen_at"] = (
        datetime.now(timezone.utc).isoformat()
    )

    with FROZEN_MANIFEST_PATH.open(
        "x",
        encoding="utf-8",
    ) as file:

        json.dump(
            current,
            file,
            ensure_ascii=False,
            indent=2,
        )

    assert load_json(
        FROZEN_MANIFEST_PATH
    ) == current

    print(
        "\n[PASS] Frozen manifest created"
    )

    return current


def main():

    print("FREEZE NOISY INPUT EVALUATION")

    print("=" * 60)

    manifest = freeze_or_verify()

    totals = manifest["totals"]

    print("\nFROZEN ACCEPTANCE CRITERIA")

    print("=" * 60)

    criteria = manifest["acceptance_criteria"]

    for key, value in criteria.items():

        print(f"{key}: {value}")

    print("\nFINAL FREEZE VALIDATION")

    print("=" * 60)

    print("Model:", manifest["model"])

    print("Subjects:", totals["subjects"])

    print(
        "Benchmark variants:",
        totals["benchmark_variants"],
    )

    print(
        "Prompt fingerprints:",
        totals["planned_experiments"],
    )

    print(
        "Source file fingerprints:",
        len(manifest["source_file_hashes"]),
    )

    print(
        "Noise operations:",
        totals["noise_operations"],
    )

    print(
        "Planned experiments:",
        totals["planned_experiments"],
    )

    print(
        "Planned concept instances:",
        totals["planned_concept_instances"],
    )

    print(
        "Planned evaluated pairs:",
        totals["planned_evaluated_pairs"],
    )

    print("Qualitative review: ACCEPTED WITH LIMITATIONS")

    print("Dataset fingerprints: PASS")

    print("Prompt fingerprints: RECORDED")

    print("Acceptance criteria: FROZEN")

    print("Original datasets modified: 0")

    print("API requests: 0")

    print("Production configuration selected: False")

    print("\nFrozen at:", manifest["frozen_at"])

    print("\nFrozen manifest:")

    print(FROZEN_MANIFEST_PATH)

    print(
        "\nFrozen manifest SHA-256:",
        hash_file(FROZEN_MANIFEST_PATH),
    )

    print("\nNoisy input evaluation frozen successfully.")


if __name__ == "__main__":
    main()
