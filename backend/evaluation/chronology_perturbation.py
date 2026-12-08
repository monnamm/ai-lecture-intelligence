
import random

from copy import deepcopy

from lecture_topic_grouper import (
    build_concept_index,
    validate_topic_grouping,
)


CLASSIFICATION_KEYS = (
    "explained_concepts",
    "mentioned_concepts",
    "uncertain_concepts",
)


def extract_concepts(dataset):
    concepts = []

    for key in CLASSIFICATION_KEYS:
        concepts.extend(
            dataset.get(key, [])
        )

    return concepts


def create_chronology_variant(
    dataset: dict,
    seed: int,
) -> dict:

    if "reference_sections" not in dataset:
        raise ValueError(
            "A reference grouping is required."
        )

    original_index = build_concept_index(
        dataset
    )

    if len(original_index) < 2:
        raise ValueError(
            "At least two concepts are required."
        )

    original_reference = {
        "sections": dataset["reference_sections"]
    }

    validation = validate_topic_grouping(
        original_reference,
        original_index,
    )

    if not validation["valid"]:
        raise ValueError(
            "Original reference grouping is invalid."
        )

    original_ids = list(original_index)

    original_timestamps = [
        original_index[concept_id]["timestamp"]
        for concept_id in original_ids
    ]

    if len(set(original_timestamps)) != len(
        original_timestamps
    ):
        raise ValueError(
            "Chronology perturbation currently "
            "requires unique timestamps."
        )

    shuffled_timestamps = (
        original_timestamps.copy()
    )

    rng = random.Random(seed)

    rng.shuffle(shuffled_timestamps)

    # Guarantee that the chronology changes.

    if shuffled_timestamps == original_timestamps:
        shuffled_timestamps = (
            shuffled_timestamps[1:]
            + shuffled_timestamps[:1]
        )

    timestamp_mapping = dict(
        zip(
            original_timestamps,
            shuffled_timestamps,
        )
    )

    variant = deepcopy(dataset)

    for key in CLASSIFICATION_KEYS:
        for concept in variant.get(key, []):

            original_timestamp = concept["timestamp"]

            concept["timestamp"] = (
                timestamp_mapping[original_timestamp]
            )

            # Keep timestamp metadata internally
            # consistent when it is present.

            if "evidence_timestamp" in concept:
                evidence = concept["evidence_timestamp"]

                if evidence is not None:
                    concept["evidence_timestamp"] = (
                        timestamp_mapping.get(
                            evidence,
                            evidence,
                        )
                    )

    new_index = build_concept_index(
        variant
    )

    new_id_by_timestamp = {
        concept["timestamp"]: concept_id
        for concept_id, concept in new_index.items()
    }

    id_mapping = {}

    for original_id, concept in original_index.items():

        new_timestamp = timestamp_mapping[
            concept["timestamp"]
        ]

        id_mapping[original_id] = (
            new_id_by_timestamp[new_timestamp]
        )

    remapped_sections = []

    for section in dataset["reference_sections"]:

        remapped_ids = [
            id_mapping[concept_id]
            for concept_id in section["concept_ids"]
        ]

        remapped_ids.sort(
            key=lambda concept_id: (
                new_index[concept_id]["timestamp"]
            )
        )

        remapped_sections.append({
            "title": section["title"],
            "concept_ids": remapped_ids,
        })

    remapped_sections.sort(
        key=lambda section: (
            new_index[
                section["concept_ids"][0]
            ]["timestamp"]
        )
    )

    variant["reference_sections"] = (
        remapped_sections
    )

    variant["dataset_name"] = (
        f"{dataset['dataset_name']}"
        f"_chronology_seed_{seed}"
    )

    variant["dataset_type"] = (
        "synthetic_chronology_perturbation"
    )

    variant["perturbation"] = {
        "type": "timestamp_permutation",
        "seed": seed,
        "source_dataset": dataset["dataset_name"],
        "timestamp_mapping": timestamp_mapping,
        "concept_id_mapping": id_mapping,
        "changed_timestamps": sum(
            original != modified
            for original, modified in
            timestamp_mapping.items()
        ),
    }

    final_validation = validate_topic_grouping(
        {"sections": variant["reference_sections"]},
        new_index,
    )

    if not final_validation["valid"]:
        raise ValueError(
            "Remapped reference grouping is invalid."
        )

    return variant
