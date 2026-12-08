
import json

from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from lecture_topic_grouper import (
    build_concept_index,
    build_topic_grouping_prompt,
)

from lecture_topic_grouper_experimental import (
    SUPPORTED_CONFIGURATIONS,
    prepare_experimental_input,
    build_experimental_grouping_prompt,
    discover_experimental_topics,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

DATASET_PATH = (
    BACKEND_DIR
    / "evaluation"
    / "robustness_datasets"
    / "chronology"
    / "ml_seed_42.json"
)


def main():

    dataset = json.loads(
        DATASET_PATH.read_text(
            encoding="utf-8"
        )
    )

    original_dataset = deepcopy(dataset)

    concept_index = build_concept_index(
        dataset
    )

    original_index = deepcopy(
        concept_index
    )

    print("EXPERIMENTAL TOPIC PROMPT TESTS")
    print("=" * 60)

    # Test 1: Baseline must remain identical.

    baseline_prompt = (
        build_experimental_grouping_prompt(
            concept_index,
            "v1_baseline",
        )
    )

    assert baseline_prompt == (
        build_topic_grouping_prompt(
            concept_index
        )
    )

    print("[PASS] V1 baseline prompt unchanged")

    # Test 2: V2 retains timestamps.

    v2_input = prepare_experimental_input(
        concept_index,
        "v2_semantic_first",
    )

    assert all(
        set(concept) == {
            "concept_id",
            "concept",
            "explanation",
            "timestamp",
        }
        for concept in v2_input
    )

    print("[PASS] V2 retains original timestamps")

    # Test 3: V3 removes explicit timestamps.

    v3_input = prepare_experimental_input(
        concept_index,
        "v3_timestamp_hidden",
    )

    assert all(
        set(concept) == {
            "concept_id",
            "concept",
            "explanation",
        }
        for concept in v3_input
    )

    print("[PASS] V3 hides explicit timestamps")

    # Test 4: V2 and V3 differ only in
    # explicit timestamp visibility.

    v2_without_timestamps = [
        {
            key: value
            for key, value in concept.items()
            if key != "timestamp"
        }
        for concept in v2_input
    ]

    assert v2_without_timestamps == v3_input

    print("[PASS] Academic content identical in V2 and V3")

    # Test 5: Prompt instructions are identical.

    v2_prompt = build_experimental_grouping_prompt(
        concept_index,
        "v2_semantic_first",
    )

    v3_prompt = build_experimental_grouping_prompt(
        concept_index,
        "v3_timestamp_hidden",
    )

    delimiter = "LECTURE CONCEPTS:\n"

    v2_instructions, v2_data = (
        v2_prompt.split(delimiter, 1)
    )

    v3_instructions, v3_data = (
        v3_prompt.split(delimiter, 1)
    )

    assert v2_instructions == v3_instructions

    assert json.loads(v2_data) == v2_input
    assert json.loads(v3_data) == v3_input

    print("[PASS] V2 and V3 instructions identical")

    # Test 6: Semantic grouping instructions present.

    assert (
        "Academic relationships must take priority"
        in v2_prompt
    )

    assert (
        "Chronological presentation will be handled"
        in v2_prompt
    )

    print("[PASS] Semantic-first instructions present")

    # Test 7: All configurations retain every ID.

    for configuration in SUPPORTED_CONFIGURATIONS:

        grouping_input = prepare_experimental_input(
            concept_index,
            configuration,
        )

        observed_ids = [
            concept["concept_id"]
            for concept in grouping_input
        ]

        assert len(observed_ids) == len(
            concept_index
        )

        assert set(observed_ids) == set(
            concept_index
        )

    print("[PASS] All configurations preserve concept IDs")

    # Test 8: Reference metadata cannot alter prompts.

    modified_dataset = deepcopy(dataset)

    modified_dataset["reference_sections"] = []

    modified_dataset["perturbation"] = {
        "test": "REFERENCE_LEAKAGE_TEST"
    }

    modified_index = build_concept_index(
        modified_dataset
    )

    for configuration in SUPPORTED_CONFIGURATIONS:

        original_prompt = (
            build_experimental_grouping_prompt(
                concept_index,
                configuration,
            )
        )

        modified_prompt = (
            build_experimental_grouping_prompt(
                modified_index,
                configuration,
            )
        )

        assert original_prompt == modified_prompt

    print("[PASS] Reference metadata excluded from prompts")

    # Test 9: Original data must remain unchanged.

    assert dataset == original_dataset

    assert concept_index == original_index

    print("[PASS] Original concept records unchanged")

    # Test 10: Unsupported configurations rejected.

    try:

        build_experimental_grouping_prompt(
            concept_index,
            "invalid_configuration",
        )

    except ValueError:

        print("[PASS] Unsupported configuration rejected")

    else:

        raise AssertionError(
            "Invalid configuration was accepted."
        )

    # Test 11: Verify full reconstruction using
    # a mocked Gemini response. No network requests.

    mock_response = {
        "sections": deepcopy(
            dataset["reference_sections"]
        )
    }

    with patch(
        "lecture_summariser.generate_json_response",
        return_value=mock_response,
    ) as mocked_api:

        for configuration in SUPPORTED_CONFIGURATIONS:

            result = discover_experimental_topics(
                organised_summary=dataset,
                client=None,
                model="mock-model",
                configuration=configuration,
            )

            assert result["configuration"] == configuration

            assert result["total_concepts"] == len(
                concept_index
            )

            observed_ids = []

            for section in result["sections"]:

                timestamps = [
                    concept["timestamp"]
                    for concept in section["concepts"]
                ]

                assert timestamps == sorted(timestamps)

                for concept in section["concepts"]:

                    concept_id = concept["concept_id"]

                    observed_ids.append(concept_id)

                    assert concept == (
                        concept_index[concept_id]
                    )

            assert len(observed_ids) == len(
                concept_index
            )

            assert set(observed_ids) == set(
                concept_index
            )

            section_starts = [
                section["start_timestamp"]
                for section in result["sections"]
            ]

            assert section_starts == sorted(
                section_starts
            )

        assert mocked_api.call_count == 3

    print("[PASS] All configurations reconstruct original records")

    # Test 12: Reject structurally invalid responses.

    invalid_response = {
        "sections": [
            {
                "title": "Invalid section",
                "concept_ids": ["C999"],
            }
        ]
    }

    with patch(
        "lecture_summariser.generate_json_response",
        return_value=invalid_response,
    ):

        for configuration in SUPPORTED_CONFIGURATIONS:

            try:

                discover_experimental_topics(
                    organised_summary=dataset,
                    client=None,
                    model="mock-model",
                    configuration=configuration,
                )

            except ValueError:

                pass

            else:

                raise AssertionError(
                    "Invalid response accepted."
                )

    print("[PASS] All configurations reject invalid responses")

    print("\nPROMPT STATISTICS")
    print("-" * 60)

    for configuration in SUPPORTED_CONFIGURATIONS:

        prompt = build_experimental_grouping_prompt(
            concept_index,
            configuration,
        )

        print(
            f"{configuration}: "
            f"{len(prompt)} characters"
        )

    print("\nConfigurations:", len(SUPPORTED_CONFIGURATIONS))

    print("Validation checks passed: 12")

    print("Actual API requests: 0")

    print("\nAll experimental topic prompt tests passed.")


if __name__ == "__main__":
    main()
