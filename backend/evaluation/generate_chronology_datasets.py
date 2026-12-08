
import json

from copy import deepcopy
from itertools import combinations
from pathlib import Path

from evaluation.chronology_perturbation import (
    create_chronology_variant,
)

from lecture_topic_grouper import (
    build_concept_index,
    build_topic_grouping_prompt,
    validate_topic_grouping,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

EVALUATION_DIR = BACKEND_DIR / "evaluation"

OUTPUT_DIR = (
    EVALUATION_DIR
    / "robustness_datasets"
    / "chronology"
)

SEEDS = (42, 123, 2026)

DATASETS = {
    "ml": "ml_topic_grouping_eval.json",
    "os": "os_topic_grouping_eval.json",
    "psychology": "psychology_topic_grouping_eval.json",
}


def load_json(path):
    return json.loads(
        path.read_text(encoding="utf-8")
    )


def save_json(path, data):

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )


def membership_map(sections):

    return {
        concept_id: section_number

        for section_number, section in
        enumerate(sections)

        for concept_id in section["concept_ids"]
    }


def validate_variant(original, variant):

    original_index = build_concept_index(
        original
    )

    variant_index = build_concept_index(
        variant
    )

    metadata = variant["perturbation"]

    id_mapping = metadata["concept_id_mapping"]

    assert len(original_index) == len(
        variant_index
    )

    assert set(id_mapping) == set(
        original_index
    )

    assert set(id_mapping.values()) == set(
        variant_index
    )

    assert metadata["changed_timestamps"] > 0

    original_timestamps = {
        concept["timestamp"]
        for concept in original_index.values()
    }

    variant_timestamps = {
        concept["timestamp"]
        for concept in variant_index.values()
    }

    assert original_timestamps == variant_timestamps

    for original_id, new_id in id_mapping.items():

        original_concept = original_index[
            original_id
        ]

        variant_concept = variant_index[
            new_id
        ]

        for field in (
            "concept",
            "explanation",
            "classification",
        ):
            assert (
                original_concept[field]
                == variant_concept[field]
            )

    validation = validate_topic_grouping(
        {
            "sections":
                variant["reference_sections"]
        },
        variant_index,
    )

    assert validation["valid"]

    original_membership = membership_map(
        original["reference_sections"]
    )

    variant_membership = membership_map(
        variant["reference_sections"]
    )

    checked_pairs = 0

    for first, second in combinations(
        original_index, 2
    ):

        original_same = (
            original_membership[first]
            == original_membership[second]
        )

        variant_same = (
            variant_membership[id_mapping[first]]
            == variant_membership[id_mapping[second]]
        )

        assert original_same == variant_same

        checked_pairs += 1

    # Verify that reference and perturbation
    # metadata do not influence the AI prompt.

    original_prompt = build_topic_grouping_prompt(
        variant_index
    )

    modified_metadata = deepcopy(variant)

    modified_metadata["reference_sections"] = []

    modified_metadata["perturbation"] = {
        "test": "REFERENCE_LEAKAGE_TEST"
    }

    modified_prompt = build_topic_grouping_prompt(
        build_concept_index(modified_metadata)
    )

    assert original_prompt == modified_prompt

    return {
        "valid": True,
        "concept_count": len(variant_index),
        "preserved_pair_relationships": checked_pairs,
        "changed_timestamps": (
            metadata["changed_timestamps"]
        ),
        "changed_timestamp_rate": (
            metadata["changed_timestamps"]
            / len(variant_index)
        ),
    }


def main():

    print("CHRONOLOGY ROBUSTNESS DATASET GENERATOR")
    print("=" * 60)

    manifest = {
        "experiment_type": "chronology_robustness",
        "seeds": list(SEEDS),
        "datasets": [],
    }

    for dataset_key, filename in DATASETS.items():

        source_path = EVALUATION_DIR / filename

        original = load_json(source_path)

        original_copy = deepcopy(original)

        seen_permutations = set()

        print(f"\n{original['subject'].upper()}")
        print("-" * 60)

        for seed in SEEDS:

            variant = create_chronology_variant(
                original,
                seed=seed,
            )

            validation = validate_variant(
                original,
                variant,
            )

            assert original == original_copy

            permutation = tuple(
                sorted(
                    variant["perturbation"][
                        "timestamp_mapping"
                    ].items()
                )
            )

            assert permutation not in seen_permutations

            seen_permutations.add(permutation)

            output_path = (
                OUTPUT_DIR
                / f"{dataset_key}_seed_{seed}.json"
            )

            save_json(
                output_path,
                variant,
            )

            # Confirm the saved dataset can
            # be loaded without losing data.

            assert load_json(output_path) == variant

            manifest["datasets"].append({
                "dataset_key": dataset_key,
                "subject": original["subject"],
                "dataset_name": variant["dataset_name"],
                "seed": seed,
                "source_path": str(
                    source_path.relative_to(
                        BACKEND_DIR
                    )
                ),
                "variant_path": str(
                    output_path.relative_to(
                        BACKEND_DIR
                    )
                ),
                "validation": validation,
            })

            print(
                f"[PASS] Seed {seed} | "
                f"Changed timestamps: "
                f"{validation['changed_timestamps']}/"
                f"{validation['concept_count']} | "
                f"Preserved pairs: "
                f"{validation['preserved_pair_relationships']}"
            )

            print(
                f"       Saved: {output_path.name}"
            )

    manifest["variant_count"] = len(
        manifest["datasets"]
    )

    manifest["total_concept_instances"] = sum(
        item["validation"]["concept_count"]
        for item in manifest["datasets"]
    )

    manifest["total_preserved_pair_relationships"] = sum(
        item["validation"][
            "preserved_pair_relationships"
        ]
        for item in manifest["datasets"]
    )

    manifest_path = (
        OUTPUT_DIR / "manifest.json"
    )

    save_json(
        manifest_path,
        manifest,
    )

    print("\nGENERATION SUMMARY")
    print("=" * 60)

    print(
        "Academic subjects:",
        len(DATASETS),
    )

    print(
        "Generated variants:",
        manifest["variant_count"],
    )

    print(
        "Concept instances:",
        manifest["total_concept_instances"],
    )

    print(
        "Preserved pair relationships:",
        manifest[
            "total_preserved_pair_relationships"
        ],
    )

    print("API requests: 0")

    print("\nManifest:")
    print(manifest_path)

    print(
        "\nAll chronology datasets "
        "generated and validated."
    )


if __name__ == "__main__":
    main()
