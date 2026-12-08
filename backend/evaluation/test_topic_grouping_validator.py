
from lecture_topic_grouper import (
    validate_topic_grouping,
)


CONCEPT_INDEX = {
    "C001": {"concept": "Concept 1"},
    "C002": {"concept": "Concept 2"},
    "C003": {"concept": "Concept 3"},
    "C004": {"concept": "Concept 4"},
}


def run_test(
    name,
    response,
    expected_valid,
    expected_error=None,
):
    result = validate_topic_grouping(
        response,
        CONCEPT_INDEX,
    )

    assert result["valid"] == expected_valid, (
        f"{name} failed: {result}"
    )

    if expected_error:
        assert any(
            expected_error in error
            for error in result["errors"]
        ), f"Expected error not found: {result}"

    print(f"[PASS] {name}")

    for error in result["errors"]:
        print(f"       Detected: {error}")


def main():
    print("TOPIC GROUPING VALIDATOR TESTS")
    print("=" * 60)

    # Test 1: Valid grouping.
    run_test(
        "Valid grouping",
        {
            "sections": [
                {
                    "title": "Topic A",
                    "concept_ids": ["C001", "C002"],
                },
                {
                    "title": "Topic B",
                    "concept_ids": ["C003", "C004"],
                },
            ]
        },
        True,
    )

    # Test 2: Missing concept.
    run_test(
        "Missing concept",
        {
            "sections": [
                {
                    "title": "Topic A",
                    "concept_ids": [
                        "C001", "C002", "C003"
                    ],
                }
            ]
        },
        False,
        "Missing concept IDs",
    )

    # Test 3: Duplicate concept.
    run_test(
        "Duplicate concept",
        {
            "sections": [
                {
                    "title": "Topic A",
                    "concept_ids": ["C001", "C002"],
                },
                {
                    "title": "Topic B",
                    "concept_ids": [
                        "C002", "C003", "C004"
                    ],
                },
            ]
        },
        False,
        "Duplicate concept IDs",
    )

    # Test 4: Invented concept.
    run_test(
        "Invented concept",
        {
            "sections": [
                {
                    "title": "Topic A",
                    "concept_ids": [
                        "C001",
                        "C002",
                        "C003",
                        "C004",
                        "C999",
                    ],
                }
            ]
        },
        False,
        "Unknown concept IDs",
    )

    # Test 5: Empty section.
    run_test(
        "Empty section",
        {
            "sections": [
                {
                    "title": "Topic A",
                    "concept_ids": [
                        "C001", "C002",
                        "C003", "C004",
                    ],
                },
                {
                    "title": "Topic B",
                    "concept_ids": [],
                },
            ]
        },
        False,
        "contains no concepts",
    )

    # Test 6: Empty title.
    run_test(
        "Invalid section title",
        {
            "sections": [
                {
                    "title": "",
                    "concept_ids": [
                        "C001", "C002",
                        "C003", "C004",
                    ],
                }
            ]
        },
        False,
        "invalid title",
    )

    # Test 7: Invalid JSON structure.
    run_test(
        "Invalid response structure",
        {
            "topics": []
        },
        False,
        "Sections must be a list",
    )

    # Test 8: Unexpected section field.
    run_test(
        "Unexpected section field",
        {
            "sections": [
                {
                    "title": "Topic A",
                    "concept_ids": [
                        "C001", "C002",
                        "C003", "C004",
                    ],
                    "explanation": "Invented content",
                }
            ]
        },
        False,
        "unexpected fields",
    )

    print("\n" + "=" * 60)
    print("All 8 validator tests passed.")


if __name__ == "__main__":
    main()
