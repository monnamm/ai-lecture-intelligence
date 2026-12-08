
import json
import hashlib

from pathlib import Path
from copy import deepcopy
from collections import Counter

from evaluation.noise_perturbation import (
    NOISE_LEVELS,
    create_noise_variant,
)

from evaluation.test_noise_perturbation import (
    validate_reference,
    validate_concept_records,
    validate_noise_accounting,
    validate_prompt_isolation,
)

from lecture_topic_grouper import (
    build_concept_index,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

OUTPUT_DIR = (
    BACKEND_DIR
    / "evaluation"
    / "robustness_datasets"
    / "noise"
)

MANIFEST_PATH = OUTPUT_DIR / "manifest.json"

DATASETS = {
    "ml": "ml_topic_grouping_eval.json",
    "os": "os_topic_grouping_eval.json",
    "psychology": "psychology_topic_grouping_eval.json",
}

SEEDS = (42, 123, 2026)

CONFIGURATIONS = (
    "v1_baseline",
    "v3_timestamp_hidden",
)


def load_json(path):

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def hash_file(path):

    return hashlib.sha256(
        path.read_bytes()
    ).hexdigest()


def save_json(path, data):

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Preserve existing files if their content matches.
    # Reject unexpected differences instead of overwriting.

    if path.exists():

        if load_json(path) != data:

            raise RuntimeError(
                f"Existing file differs: {path}"
            )

        return "verified"

    temporary_path = path.with_suffix(".tmp")

    temporary_path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    temporary_path.replace(path)

    assert load_json(path) == data

    return "created"


def relative_path(path):

    return str(
        path.relative_to(BACKEND_DIR)
    )


def validate_variant(original, variant):

    concept_count = validate_concept_records(
        original,
        variant,
    )

    preserved_pairs = validate_reference(
        original,
        variant,
    )

    operations = validate_noise_accounting(
        original,
        variant,
    )

    validate_prompt_isolation(variant)

    original_index = build_concept_index(
        original
    )

    variant_index = build_concept_index(
        variant
    )

    assert set(original_index) == set(
        variant_index
    )

    metadata = variant["perturbation"]

    if metadata["noise_level"] == "clean":

        assert original_index == variant_index

        assert metadata["applied_operations"] == 0

    else:

        assert metadata["applied_operations"] > 0

        assert original_index != variant_index

    return {
        "valid": True,
        "concept_count": concept_count,
        "preserved_pair_relationships": preserved_pairs,
        "operation_distribution": dict(operations),
        "concept_metadata_preserved": True,
        "reference_preserved": True,
        "change_logs_valid": True,
        "prompt_isolation_valid": True,
    }


def generate_dataset_variants(
    dataset_key,
    filename,
):

    source_path = (
        BACKEND_DIR
        / "evaluation"
        / filename
    )

    original = load_json(source_path)

    original_snapshot = deepcopy(original)

    original_hash = hash_file(source_path)

    entries = []

    print("\n" + "=" * 60)
    print(original["subject"].upper())
    print("=" * 60)

    for noise_level in NOISE_LEVELS:

        # Clean content is identical across seeds.
        # Save only one clean control.

        selected_seeds = (
            (42,)
            if noise_level == "clean"
            else SEEDS
        )

        for seed in selected_seeds:

            variant = create_noise_variant(
                original,
                noise_level,
                seed,
            )

            repeated = create_noise_variant(
                original,
                noise_level,
                seed,
            )

            assert variant == repeated

            validation = validate_variant(
                original,
                variant,
            )

            assert original == original_snapshot

            metadata = variant["perturbation"]

            if noise_level == "clean":

                output_filename = (
                    f"{dataset_key}_clean.json"
                )

            else:

                output_filename = (
                    f"{dataset_key}_{noise_level}"
                    f"_seed_{seed}.json"
                )

            output_path = (
                OUTPUT_DIR / output_filename
            )

            file_status = save_json(
                output_path,
                variant,
            )

            entry = {
                "dataset_key": dataset_key,
                "dataset_name": variant["dataset_name"],
                "subject": original["subject"],
                "noise_level": noise_level,
                "seed": seed,
                "source_path": relative_path(source_path),
                "source_sha256": original_hash,
                "variant_path": relative_path(output_path),
                "variant_sha256": hash_file(output_path),
                "target_noise_rate":
                    metadata["target_noise_rate"],
                "realised_noise_rate":
                    metadata["realised_noise_rate"],
                "original_word_count":
                    metadata["original_word_count"],
                "requested_operations":
                    metadata["requested_operations"],
                "applied_operations":
                    metadata["applied_operations"],
                "modified_explanations":
                    metadata["modified_explanations"],
                "validation": validation,
            }

            entries.append(entry)

            print(
                f"[PASS] {output_filename} | "
                f"Noise: "
                f"{metadata['realised_noise_rate']:.2%} | "
                f"Operations: "
                f"{metadata['applied_operations']} | "
                f"{file_status}"
            )

    assert len(entries) == 10

    assert original == original_snapshot

    assert load_json(source_path) == (
        original_snapshot
    )

    assert hash_file(source_path) == original_hash

    print("[PASS] Original dataset unchanged")

    return entries


def build_manifest(entries):

    level_counts = Counter(
        entry["noise_level"]
        for entry in entries
    )

    operation_totals = Counter()

    for entry in entries:

        operation_totals.update(
            entry["validation"][
                "operation_distribution"
            ]
        )

    total_concepts = sum(
        entry["validation"]["concept_count"]
        for entry in entries
    )

    total_pairs = sum(
        entry["validation"][
            "preserved_pair_relationships"
        ]
        for entry in entries
    )

    total_operations = sum(
        entry["applied_operations"]
        for entry in entries
    )

    assert len(entries) == 30

    assert len({
        entry["dataset_name"]
        for entry in entries
    }) == 30

    assert len({
        entry["variant_path"]
        for entry in entries
    }) == 30

    assert dict(level_counts) == {
        "clean": 3,
        "light": 9,
        "moderate": 9,
        "heavy": 9,
    }

    assert total_concepts == 280

    assert total_pairs == 1170

    assert total_operations == 864

    assert sum(
        operation_totals.values()
    ) == total_operations

    manifest = {
        "experiment_type":
            "explanation_noise_robustness",

        "dataset_count": len(DATASETS),

        "variant_count": len(entries),

        "noise_levels": NOISE_LEVELS,

        "seeds": list(SEEDS),

        "clean_controls_per_subject": 1,

        "variants_by_noise_level":
            dict(level_counts),

        "total_concept_instances":
            total_concepts,

        "total_preserved_pair_relationships":
            total_pairs,

        "total_noise_operations":
            total_operations,

        "operation_distribution":
            dict(operation_totals),

        "planned_configurations":
            list(CONFIGURATIONS),

        "planned_experiments":
            len(entries) * len(CONFIGURATIONS),

        "planned_concept_instances":
            total_concepts * len(CONFIGURATIONS),

        "planned_evaluated_pairs":
            total_pairs * len(CONFIGURATIONS),

        "datasets": entries,

        "limitations": [
            "Noise is simulated at the explanation level.",
            "Concept names and timestamps remain unchanged.",
            "Noise levels are not cumulative.",
            "Realised rates measure selected original "
            "word tokens, not word error rate.",
            "Only eligible Hebrew words are perturbed.",
            "Operation labels may include transposition "
            "fallbacks to character deletion.",
            "Structural preservation does not establish "
            "semantic equivalence.",
            "Reference partitions are inherited from "
            "authored development benchmarks.",
        ],
    }

    return manifest


def main():

    print("NOISY BENCHMARK DATASET GENERATION")
    print("=" * 60)

    entries = []

    for dataset_key, filename in DATASETS.items():

        entries.extend(
            generate_dataset_variants(
                dataset_key,
                filename,
            )
        )

    manifest = build_manifest(entries)

    manifest_status = save_json(
        MANIFEST_PATH,
        manifest,
    )

    # Verify every persisted benchmark and source hash.

    for entry in manifest["datasets"]:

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

    assert load_json(MANIFEST_PATH) == manifest

    print("\nVARIANT DISTRIBUTION")
    print("=" * 60)

    for level, count in manifest[
        "variants_by_noise_level"
    ].items():

        print(f"{level}: {count}")

    print("\nNOISE OPERATION DISTRIBUTION")
    print("=" * 60)

    for operation, count in manifest[
        "operation_distribution"
    ].items():

        print(f"{operation}: {count}")

    print("\nFINAL DATASET VALIDATION")
    print("=" * 60)

    print(
        "Source datasets:",
        manifest["dataset_count"],
    )

    print(
        "Benchmark variants:",
        manifest["variant_count"],
    )

    print(
        "Concept instances:",
        manifest["total_concept_instances"],
    )

    print(
        "Preserved pair relationships:",
        manifest["total_preserved_pair_relationships"],
    )

    print(
        "Total noise operations:",
        manifest["total_noise_operations"],
    )

    print("Reference preservation: 100%")
    print("Concept metadata preservation: PASS")
    print("Change log reconstruction: PASS")
    print("Prompt isolation: PASS")
    print("Source fingerprints: PASS")
    print("Variant fingerprints: PASS")
    print("Original datasets modified: 0")
    print("API requests: 0")

    print("\nLIVE EXPERIMENT PLAN")
    print("=" * 60)

    print(
        "Configurations:",
        len(CONFIGURATIONS),
    )

    print(
        "Planned experiments:",
        manifest["planned_experiments"],
    )

    print(
        "Concept instances:",
        manifest["planned_concept_instances"],
    )

    print(
        "Evaluated pairs:",
        manifest["planned_evaluated_pairs"],
    )

    print("\nManifest:")
    print(MANIFEST_PATH)

    print("Manifest status:", manifest_status)

    print(
        "Manifest SHA-256:",
        hash_file(MANIFEST_PATH),
    )

    print("\nNoisy benchmark generation completed.")


if __name__ == "__main__":
    main()
