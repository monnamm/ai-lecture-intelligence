
import json

from copy import deepcopy
from pathlib import Path

from lecture_topic_grouper import (
    build_concept_index,
    validate_topic_grouping,
    reconstruct_topic_sections,
)

from evaluation.evaluate_topic_grouping import (
    evaluate_grouping,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

REAL_LECTURE_DIR = (
    BACKEND_DIR
    / "data"
    / "real_lectures"
)

SOURCE_PATH = (
    REAL_LECTURE_DIR
    / "structured_summary_30min_v2.json"
)

REFERENCE_PATH = (
    REAL_LECTURE_DIR
    / "topic_grouped_summary_30min_v2.json"
)

OUTPUT_PATH = (
    REAL_LECTURE_DIR
    / "automata_real_topic_grouping_eval.json"
)

CLASSIFICATION_KEYS = (
    "explained_concepts",
    "mentioned_concepts",
    "uncertain_concepts",
)


def load_json(path):

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def concept_identity(concept):

    return (
        concept["concept"],
        concept["timestamp"],
    )


def build_reference_sections(
    reference_summary,
    concept_index,
):

    identity_to_id = {}

    for concept_id, concept in concept_index.items():

        identity = concept_identity(concept)

        if identity in identity_to_id:

            raise ValueError(
                f"Duplicate concept identity: {identity}"
            )

        identity_to_id[identity] = concept_id

    reference_sections = []

    for section in reference_summary["sections"]:

        concept_ids = []

        for concept in section["concepts"]:

            identity = concept_identity(concept)

            if identity not in identity_to_id:

                raise ValueError(
                    "Reference concept not found "
                    f"in source summary: {identity}"
                )

            concept_ids.append(
                identity_to_id[identity]
            )

        reference_sections.append({
            "title": section["title"],
            "concept_ids": concept_ids,
        })

    return reference_sections


def main():

    print("REAL LECTURE BENCHMARK PREPARATION")
    print("=" * 60)

    assert SOURCE_PATH.is_file()
    assert REFERENCE_PATH.is_file()

    source = load_json(SOURCE_PATH)

    reference_summary = load_json(
        REFERENCE_PATH
    )

    original_source = deepcopy(source)

    original_reference = deepcopy(
        reference_summary
    )

    concept_index = build_concept_index(
        source
    )

    assert len(concept_index) == 13

    assert len(concept_index) == (
        source["total_concepts"]
    )

    print("[PASS] Source summary loaded")

    print("[PASS] Reference grouping loaded")

    print(
        "[PASS] Original concepts:",
        len(concept_index),
    )

    reference_sections = (
        build_reference_sections(
            reference_summary,
            concept_index,
        )
    )

    reference_response = {
        "sections": reference_sections
    }

    validation = validate_topic_grouping(
        reference_response,
        concept_index,
    )

    if not validation["valid"]:

        raise ValueError(
            "Invalid reference grouping: "
            + "; ".join(validation["errors"])
        )

    assert len(reference_sections) == 3

    print("[PASS] Reference sections validated")

    dataset = {
        "dataset_name": (
            "automata_real_lecture_topic_grouping_v1"
        ),

        "dataset_type": "real_lecture_derived",

        "subject": "Automata Theory",

        "reference_type": (
            "keyword_based_baseline"
        ),

        "lecture_duration_minutes": 30,

        "chunk_count": source["chunk_count"],

        "total_concepts": len(concept_index),
    }

    for key in CLASSIFICATION_KEYS:

        dataset[key] = deepcopy(
            source.get(key, [])
        )

    dataset["reference_sections"] = (
        reference_sections
    )

    reconstructed_index = build_concept_index(
        dataset
    )

    assert reconstructed_index == concept_index

    print("[PASS] Original concept records preserved")

    reconstructed_reference = (
        reconstruct_topic_sections(
            reference_response,
            reconstructed_index,
        )
    )

    metrics = evaluate_grouping(
        reference_summary,
        reconstructed_reference,
    )

    assert metrics["identical_partition"]

    assert metrics["pairwise_f1"] == 1.0

    assert metrics["total_pairs"] == 78

    print("[PASS] Original reference partition preserved")

    assert source == original_source

    assert reference_summary == original_reference

    print("[PASS] Source objects unchanged")

    print("\nREFERENCE SECTIONS")
    print("=" * 60)

    for section in reference_sections:

        print(f"\n{section['title']}")

        for concept_id in section["concept_ids"]:

            concept = concept_index[concept_id]

            print(
                f"  {concept_id} | "
                f"[{concept['timestamp']}] "
                f"{concept['concept']}"
            )

    temporary_path = OUTPUT_PATH.with_suffix(
        ".tmp"
    )

    temporary_path.write_text(
        json.dumps(
            dataset,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    temporary_path.replace(OUTPUT_PATH)

    assert load_json(OUTPUT_PATH) == dataset

    assert load_json(SOURCE_PATH) == original_source

    assert load_json(REFERENCE_PATH) == (
        original_reference
    )

    print("\nBENCHMARK STATISTICS")
    print("=" * 60)

    print("Dataset:", dataset["dataset_name"])

    print("Dataset type:", dataset["dataset_type"])

    print("Reference type:", dataset["reference_type"])

    print("Subject:", dataset["subject"])

    print("Concepts:", len(concept_index))

    print("Reference sections:", len(reference_sections))

    print("Concept pairs:", metrics["total_pairs"])

    print("Reference preservation: 100%")

    print("API requests: 0")

    print("\nSaved benchmark:")
    print(OUTPUT_PATH)

    print("\nReal lecture benchmark prepared successfully.")


if __name__ == "__main__":
    main()
