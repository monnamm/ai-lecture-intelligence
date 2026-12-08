
import json
import random
import re
import math

from copy import deepcopy
from pathlib import Path
from itertools import combinations
from collections import Counter

from evaluation.noise_perturbation import (
    NOISE_LEVELS,
    NOISE_OPERATIONS,
    CLASSIFICATION_KEYS,
    apply_noise_operation,
    perturb_explanation,
    create_noise_variant,
    is_eligible_word,
)

from lecture_topic_grouper import (
    build_concept_index,
    validate_topic_grouping,
)

from lecture_topic_grouper_experimental import (
    build_experimental_grouping_prompt,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

DATASETS = {
    "Machine Learning":
        "ml_topic_grouping_eval.json",

    "Operating Systems":
        "os_topic_grouping_eval.json",

    "Psychology":
        "psychology_topic_grouping_eval.json",
}

SEEDS = (42, 123, 2026)

CONFIGURATIONS = (
    "v1_baseline",
    "v3_timestamp_hidden",
)


def load_dataset(filename):

    path = (
        BACKEND_DIR
        / "evaluation"
        / filename
    )

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def build_reference_membership(dataset):

    membership = {}

    for section_number, section in enumerate(
        dataset["reference_sections"]
    ):

        for concept_id in section["concept_ids"]:

            assert concept_id not in membership

            membership[concept_id] = section_number

    return membership


def validate_reference(original, variant):

    original_index = build_concept_index(original)

    variant_index = build_concept_index(variant)

    assert set(original_index) == set(variant_index)

    original_membership = (
        build_reference_membership(original)
    )

    variant_membership = (
        build_reference_membership(variant)
    )

    assert original_membership == variant_membership

    validation = validate_topic_grouping(
        {
            "sections": variant["reference_sections"]
        },
        variant_index,
    )

    assert validation["valid"], validation["errors"]

    preserved_pairs = 0

    for first, second in combinations(
        sorted(original_index),
        2,
    ):

        original_same = (
            original_membership[first]
            == original_membership[second]
        )

        variant_same = (
            variant_membership[first]
            == variant_membership[second]
        )

        assert original_same == variant_same

        preserved_pairs += 1

    return preserved_pairs


def validate_concept_records(original, variant):

    checked_concepts = 0

    for classification_key in CLASSIFICATION_KEYS:

        original_concepts = original.get(
            classification_key,
            [],
        )

        variant_concepts = variant.get(
            classification_key,
            [],
        )

        assert len(original_concepts) == (
            len(variant_concepts)
        )

        for original_record, variant_record in zip(
            original_concepts,
            variant_concepts,
        ):

            expected = deepcopy(original_record)

            expected["explanation"] = (
                variant_record["explanation"]
            )

            assert expected == variant_record

            checked_concepts += 1

    assert checked_concepts == (
        original["total_concepts"]
    )

    return checked_concepts


def validate_change_log(change_record):

    original = change_record["original_text"]

    tokens = re.findall(
        r"\w+|[^\w\s]+|\s+",
        original,
        flags=re.UNICODE,
    )

    original_word_count = sum(
        token.isalnum()
        for token in tokens
    )

    eligible_word_count = sum(
        is_eligible_word(token)
        for token in tokens
    )

    assert original_word_count == (
        change_record["original_word_count"]
    )

    assert eligible_word_count == (
        change_record["eligible_word_count"]
    )

    expected_requested = round(
        original_word_count
        * change_record["target_noise_rate"]
    )

    assert expected_requested == (
        change_record["requested_operations"]
    )

    expected_applied = min(
        expected_requested,
        eligible_word_count,
    )

    assert expected_applied == (
        change_record["applied_operations"]
    )

    changes = change_record["changes"]

    assert len(changes) == expected_applied

    used_positions = set()

    for change in changes:

        position = change["token_position"]

        assert 0 <= position < len(tokens)

        assert position not in used_positions

        used_positions.add(position)

        assert tokens[position] == change["original"]

        assert is_eligible_word(
            change["original"]
        )

        assert change["operation"] in (
            NOISE_OPERATIONS
        )

        assert change["replacement"] != (
            change["original"]
        )

        tokens[position] = change["replacement"]

    reconstructed = "".join(tokens)

    assert reconstructed == (
        change_record["perturbed_text"]
    )

    expected_rate = (
        expected_applied / original_word_count
        if original_word_count
        else 0.0
    )

    assert math.isclose(
        change_record["realised_noise_rate"],
        expected_rate,
        abs_tol=1e-12,
    )

    return len(changes)


def validate_noise_accounting(original, variant):

    metadata = variant["perturbation"]

    changes = metadata["concept_changes"]

    assert len(changes) == (
        original["total_concepts"]
    )

    total_words = 0
    total_requested = 0
    total_applied = 0
    modified_explanations = 0

    operations = Counter()

    original_records = {}

    variant_records = {}

    for classification_key in CLASSIFICATION_KEYS:

        for concept in original.get(
            classification_key,
            [],
        ):

            key = (
                classification_key,
                concept["concept"],
                concept["timestamp"],
            )

            assert key not in original_records

            original_records[key] = concept

        for concept in variant.get(
            classification_key,
            [],
        ):

            key = (
                classification_key,
                concept["concept"],
                concept["timestamp"],
            )

            assert key not in variant_records

            variant_records[key] = concept

    observed_keys = set()

    for change in changes:

        key = (
            change["classification_key"],
            change["concept"],
            change["timestamp"],
        )

        assert key not in observed_keys

        observed_keys.add(key)

        assert change["original_text"] == (
            original_records[key]["explanation"]
        )

        assert change["perturbed_text"] == (
            variant_records[key]["explanation"]
        )

        validate_change_log(change)

        total_words += change["original_word_count"]

        total_requested += (
            change["requested_operations"]
        )

        total_applied += (
            change["applied_operations"]
        )

        if change["original_text"] != (
            change["perturbed_text"]
        ):

            modified_explanations += 1

        operations.update(
            item["operation"]
            for item in change["changes"]
        )

    assert observed_keys == set(original_records)

    assert total_words == (
        metadata["original_word_count"]
    )

    assert total_requested == (
        metadata["requested_operations"]
    )

    assert total_applied == (
        metadata["applied_operations"]
    )

    assert modified_explanations == (
        metadata["modified_explanations"]
    )

    expected_rate = (
        total_applied / total_words
        if total_words
        else 0.0
    )

    assert math.isclose(
        metadata["realised_noise_rate"],
        expected_rate,
        abs_tol=1e-12,
    )

    return operations


def validate_prompt_isolation(variant):

    index = build_concept_index(variant)

    stripped = deepcopy(variant)

    stripped.pop("reference_sections", None)

    stripped.pop("perturbation", None)

    stripped_index = build_concept_index(
        stripped
    )

    for configuration in CONFIGURATIONS:

        full_prompt = (
            build_experimental_grouping_prompt(
                index,
                configuration,
            )
        )

        stripped_prompt = (
            build_experimental_grouping_prompt(
                stripped_index,
                configuration,
            )
        )

        assert full_prompt == stripped_prompt

        assert "concept_changes" not in full_prompt

        assert "reference_sections" not in full_prompt

        assert "original_text" not in full_prompt


def test_individual_operations():

    word = "דטרמיניסטי"

    print("\nINDIVIDUAL NOISE OPERATIONS")
    print("=" * 60)

    for operation in NOISE_OPERATIONS:

        result = apply_noise_operation(
            word,
            operation,
            random.Random(42),
        )

        assert result != word

        if operation == "character_deletion":

            assert len(result) == len(word) - 1

        elif operation == "character_transposition":

            assert len(result) == len(word)

            assert sorted(result) == sorted(word)

        elif operation == "word_repetition":

            assert result == f"{word} {word}"

        elif operation == "filler_insertion":

            assert result.endswith(f" {word}")

        print(
            f"[PASS] {operation}: "
            f"{word} -> {result}"
        )


def test_edge_cases():

    print("\nEDGE CASES")
    print("=" * 60)

    examples = {
        "empty": "",
        "whitespace": "   ",
        "punctuation": "...?!",
        "short Hebrew words": "זה לא כן",
        "English only": "Machine learning model",
        "numbers only": "123 456",
    }

    for label, text in examples.items():

        result = perturb_explanation(
            text,
            "heavy",
            random.Random(42),
        )

        assert result["perturbed_text"] == text

        assert result["applied_operations"] == 0

        validate_change_log(result)

        print(f"[PASS] {label}")

    try:

        perturb_explanation(
            "בדיקה",
            "invalid_level",
            random.Random(42),
        )

    except ValueError:

        print("[PASS] Invalid noise level rejected")

    else:

        raise AssertionError(
            "Invalid noise level accepted"
        )


def test_dataset(subject, filename):

    print("\n" + "=" * 60)
    print(subject.upper())
    print("=" * 60)

    original = load_dataset(filename)

    original_snapshot = deepcopy(original)

    operation_totals = Counter()

    variants_checked = 0
    concept_instances = 0
    preserved_pairs = 0

    for seed in SEEDS:

        previous_operations = -1

        for noise_level in NOISE_LEVELS:

            first = create_noise_variant(
                original,
                noise_level,
                seed,
            )

            second = create_noise_variant(
                original,
                noise_level,
                seed,
            )

            assert first == second

            assert original == original_snapshot

            checked = validate_concept_records(
                original,
                first,
            )

            pairs = validate_reference(
                original,
                first,
            )

            operations = validate_noise_accounting(
                original,
                first,
            )

            validate_prompt_isolation(first)

            metadata = first["perturbation"]

            assert metadata["applied_operations"] >= (
                previous_operations
            )

            previous_operations = (
                metadata["applied_operations"]
            )

            if noise_level == "clean":

                assert metadata[
                    "applied_operations"
                ] == 0

                assert metadata[
                    "modified_explanations"
                ] == 0

            else:

                assert metadata[
                    "applied_operations"
                ] > 0

            operation_totals.update(operations)

            variants_checked += 1

            concept_instances += checked

            preserved_pairs += pairs

            print(
                f"[PASS] Seed {seed} | "
                f"{noise_level:8s} | "
                f"Target: "
                f"{metadata['target_noise_rate']:.0%} | "
                f"Realised: "
                f"{metadata['realised_noise_rate']:.2%} | "
                f"Operations: "
                f"{metadata['applied_operations']}"
            )

    different_seed_outputs = set()

    for seed in SEEDS:

        variant = create_noise_variant(
            original,
            "moderate",
            seed,
        )

        index = build_concept_index(variant)

        explanations = tuple(
            record["explanation"]
            for record in index.values()
        )

        different_seed_outputs.add(explanations)

    assert len(different_seed_outputs) > 1

    assert original == original_snapshot

    assert load_dataset(filename) == original_snapshot

    print("[PASS] Different seeds produce variation")
    print("[PASS] Original dataset unchanged")
    print("[PASS] Concept metadata preserved")
    print("[PASS] Reference relationships preserved")
    print("[PASS] Change logs reconstruct exactly")
    print("[PASS] Reference and noise metadata excluded")

    return {
        "variants_checked": variants_checked,
        "concept_instances": concept_instances,
        "preserved_pairs": preserved_pairs,
        "operations": operation_totals,
    }


def main():

    print("NOISE PERTURBATION INTEGRITY TESTS")
    print("=" * 60)

    test_individual_operations()

    test_edge_cases()

    total_variants = 0
    total_concepts = 0
    total_pairs = 0

    all_operations = Counter()

    for subject, filename in DATASETS.items():

        result = test_dataset(
            subject,
            filename,
        )

        total_variants += (
            result["variants_checked"]
        )

        total_concepts += (
            result["concept_instances"]
        )

        total_pairs += (
            result["preserved_pairs"]
        )

        all_operations.update(
            result["operations"]
        )

    assert total_variants == 36

    assert total_concepts == 336

    assert total_pairs == 1404

    assert set(all_operations) == (
        set(NOISE_OPERATIONS)
    )

    print("\nNOISE OPERATION DISTRIBUTION")
    print("=" * 60)

    for operation in NOISE_OPERATIONS:

        print(
            f"{operation}: "
            f"{all_operations[operation]}"
        )

    print(
        "Total operations:",
        sum(all_operations.values()),
    )

    print("\nFINAL INTEGRITY VALIDATION")
    print("=" * 60)

    print("Datasets tested:", len(DATASETS))
    print("Seeds tested:", len(SEEDS))
    print("Noise levels tested:", len(NOISE_LEVELS))
    print("Variants validated:", total_variants)
    print("Concept instances:", total_concepts)
    print("Preserved pair relationships:", total_pairs)

    print("Deterministic generation: PASS")
    print("Seed variation: PASS")
    print("Concept metadata preservation: PASS")
    print("Reference preservation: PASS")
    print("Noise accounting: PASS")
    print("Change log reconstruction: PASS")
    print("Prompt isolation: PASS")
    print("Original dataset preservation: PASS")

    print("Dataset files created: 0")
    print("Dataset files modified: 0")
    print("API requests: 0")

    print("\nAll noise perturbation integrity tests passed.")


if __name__ == "__main__":
    main()
