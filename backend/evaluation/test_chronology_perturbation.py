
import json

from copy import deepcopy
from pathlib import Path
from itertools import combinations

from evaluation.chronology_perturbation import (
    create_chronology_variant,
)

from lecture_topic_grouper import (
    build_concept_index,
    build_topic_grouping_prompt,
    validate_topic_grouping,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

DATASET_PATH = (
    BACKEND_DIR
    / "evaluation"
    / "ml_topic_grouping_eval.json"
)


def membership_map(sections):

    return {
        concept_id: section_number

        for section_number, section in
        enumerate(sections)

        for concept_id in section["concept_ids"]
    }


def main():

    dataset = json.loads(
        DATASET_PATH.read_text(
            encoding="utf-8"
        )
    )

    original_copy = deepcopy(dataset)

    original_index = build_concept_index(
        dataset
    )

    variant = create_chronology_variant(
        dataset,
        seed=42,
    )

    new_index = build_concept_index(
        variant
    )

    metadata = variant["perturbation"]

    id_mapping = metadata["concept_id_mapping"]

    print("CHRONOLOGY PERTURBATION TESTS")
    print("=" * 60)

    assert dataset == original_copy

    print("[PASS] Original dataset unchanged")

    assert len(original_index) == len(new_index)

    print("[PASS] Concept count preserved")

    original_timestamps = {
        concept["timestamp"]
        for concept in original_index.values()
    }

    new_timestamps = {
        concept["timestamp"]
        for concept in new_index.values()
    }

    assert original_timestamps == new_timestamps

    print("[PASS] Original timestamp set preserved")

    assert metadata["changed_timestamps"] > 0

    print("[PASS] Chronology successfully disrupted")

    assert set(id_mapping) == set(original_index)

    assert set(id_mapping.values()) == set(new_index)

    print("[PASS] Concept ID mapping is bijective")

    for original_id, new_id in id_mapping.items():

        original = original_index[original_id]
        modified = new_index[new_id]

        assert original["concept"] == modified["concept"]

        assert (
            original["explanation"]
            == modified["explanation"]
        )

        assert (
            original["classification"]
            == modified["classification"]
        )

    print("[PASS] Academic content preserved")

    validation = validate_topic_grouping(
        {"sections": variant["reference_sections"]},
        new_index,
    )

    assert validation["valid"]

    print("[PASS] Remapped reference is valid")

    original_membership = membership_map(
        dataset["reference_sections"]
    )

    new_membership = membership_map(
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

        new_same = (
            new_membership[id_mapping[first]]
            == new_membership[id_mapping[second]]
        )

        assert original_same == new_same

        checked_pairs += 1

    print(
        "[PASS] All",
        checked_pairs,
        "academic pair relationships preserved"
    )

    repeated_variant = create_chronology_variant(
        dataset,
        seed=42,
    )

    assert variant == repeated_variant

    print("[PASS] Fixed seed is reproducible")

    prompt = build_topic_grouping_prompt(
        new_index
    )

    assert "reference_sections" not in prompt

    assert "concept_id_mapping" not in prompt

    assert "timestamp_mapping" not in prompt

    print("[PASS] Perturbation metadata excluded from prompt")

    print("\nORIGINAL CHRONOLOGY")
    print("-" * 60)

    for concept_id, concept in original_index.items():

        print(
            f"{concept_id} | "
            f"[{concept['timestamp']}] "
            f"{concept['concept']}"
        )

    print("\nPERTURBED CHRONOLOGY")
    print("-" * 60)

    for concept_id, concept in new_index.items():

        print(
            f"{concept_id} | "
            f"[{concept['timestamp']}] "
            f"{concept['concept']}"
        )

    print(
        "\nChanged timestamps:",
        metadata["changed_timestamps"],
    )

    print("Concepts:", len(new_index))

    print("API requests: 0")

    print("\nAll chronology perturbation tests passed.")


if __name__ == "__main__":
    main()
