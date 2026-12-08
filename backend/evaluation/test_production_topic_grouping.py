
import json
import unittest

from copy import deepcopy
from unittest.mock import Mock, patch

from lecture_topic_grouper import (
    build_concept_index,
    reconstruct_topic_sections,
)

from lecture_topic_grouper_production import (
    DEFAULT_CONFIGURATION,
    CONFIGURATION_ENV_VAR,
    ProductionGroupingError,
    ConceptIntegrityError,
    resolve_production_configuration,
    validate_concept_integrity,
    group_lecture_topics,
)


BASELINE = "v1_baseline"
CANDIDATE = "v3_timestamp_hidden"
MODEL = "gemini-3.5-flash-lite"

DISCOVERY_TARGET = (
    "lecture_topic_grouper_production."
    "discover_experimental_topics"
)

GENERATION_TARGET = (
    "lecture_summariser.generate_json_response"
)


def build_test_summary():
    return {
        "chunk_count": 2,
        "total_concepts": 4,
        "explained_concepts": [
            {
                "concept": "אוטומט סופי",
                "explanation": (
                    "מודל חישובי בעל מספר סופי של מצבים."
                ),
                "timestamp": "00:01:00",
                "classification": "explained",
                "classification_reasoning": (
                    "The concept was explicitly defined."
                ),
                "evidence_timestamp": "00:01:00",
            },
            {
                "concept": "מעבר בין מצבים",
                "explanation": (
                    "מעבר ממצב אחד למצב אחר בהתאם לקלט."
                ),
                "timestamp": "00:02:00",
                "classification": "explained",
                "classification_reasoning": (
                    "The transition mechanism was explained."
                ),
                "evidence_timestamp": "00:02:00",
            },
        ],
        "mentioned_concepts": [
            {
                "concept": "הוכחה באינדוקציה",
                "explanation": (
                    "שיטת הוכחה מתמטית."
                ),
                "timestamp": "00:06:00",
                "classification": "mentioned",
                "classification_reasoning": (
                    "The proof method was mentioned."
                ),
                "evidence_timestamp": "00:06:00",
            },
        ],
        "uncertain_concepts": [
            {
                "concept": "בסיס האינדוקציה",
                "explanation": (
                    "המקרה הראשון בהוכחת אינדוקציה."
                ),
                "timestamp": "00:07:00",
                "classification": "uncertain",
                "classification_reasoning": (
                    "The transcript evidence was limited."
                ),
                "evidence_timestamp": "00:07:00",
            },
        ],
    }


def build_test_response():
    return {
        "sections": [
            {
                "title": "אוטומטים סופיים",
                "concept_ids": [
                    "C001",
                    "C002",
                ],
            },
            {
                "title": "אינדוקציה מתמטית",
                "concept_ids": [
                    "C003",
                    "C004",
                ],
            },
        ],
    }


def build_valid_result(
    summary,
    configuration=CANDIDATE,
    model=MODEL,
):
    index = build_concept_index(
        deepcopy(summary)
    )

    result = reconstruct_topic_sections(
        build_test_response(),
        index,
    )

    result["configuration"] = configuration
    result["model"] = model
    result["chunk_count"] = summary["chunk_count"]

    return result


class TestConfigurationResolution(unittest.TestCase):

    def test_default_configuration(self):
        with patch.dict(
            "os.environ",
            {},
            clear=True,
        ):
            self.assertEqual(
                resolve_production_configuration(),
                CANDIDATE,
            )

            self.assertEqual(
                DEFAULT_CONFIGURATION,
                CANDIDATE,
            )

    def test_explicit_baseline(self):
        self.assertEqual(
            resolve_production_configuration(BASELINE),
            BASELINE,
        )

    def test_environment_configuration(self):
        with patch.dict(
            "os.environ",
            {
                CONFIGURATION_ENV_VAR: BASELINE,
            },
        ):
            self.assertEqual(
                resolve_production_configuration(),
                BASELINE,
            )

    def test_explicit_configuration_precedence(self):
        with patch.dict(
            "os.environ",
            {
                CONFIGURATION_ENV_VAR: BASELINE,
            },
        ):
            self.assertEqual(
                resolve_production_configuration(
                    CANDIDATE
                ),
                CANDIDATE,
            )

    def test_reject_experimental_configuration(self):
        with self.assertRaises(ValueError):
            resolve_production_configuration(
                "v2_semantic_first"
            )

    def test_reject_unknown_configuration(self):
        with self.assertRaises(ValueError):
            resolve_production_configuration(
                "unknown"
            )

    def test_reject_empty_configuration(self):
        with self.assertRaises(ValueError):
            resolve_production_configuration("")


class TestSuccessfulProductionGrouping(unittest.TestCase):

    def setUp(self):
        self.summary = build_test_summary()
        self.client = Mock()

    def test_default_production_grouping(self):
        with patch.dict(
            "os.environ",
            {},
            clear=True,
        ):
            with patch(
                GENERATION_TARGET,
                return_value=build_test_response(),
            ) as generate:

                result = group_lecture_topics(
                    self.summary,
                    self.client,
                    MODEL,
                )

        self.assertEqual(
            result["configuration"],
            CANDIDATE,
        )

        self.assertEqual(
            result["section_count"],
            2,
        )

        self.assertEqual(
            result["total_concepts"],
            4,
        )

        generate.assert_called_once()

        self.client.assert_not_called()

    def test_baseline_rollback_grouping(self):
        with patch(
            GENERATION_TARGET,
            return_value=build_test_response(),
        ) as generate:

            result = group_lecture_topics(
                self.summary,
                self.client,
                MODEL,
                configuration=BASELINE,
            )

        self.assertEqual(
            result["configuration"],
            BASELINE,
        )

        metadata = result["production_metadata"]

        self.assertEqual(
            metadata["effective_configuration"],
            BASELINE,
        )

        generate.assert_called_once()

    def test_production_metadata(self):
        with patch(
            GENERATION_TARGET,
            return_value=build_test_response(),
        ):
            result = group_lecture_topics(
                self.summary,
                self.client,
                MODEL,
                configuration=CANDIDATE,
            )

        metadata = result["production_metadata"]

        self.assertEqual(
            metadata["requested_configuration"],
            CANDIDATE,
        )

        self.assertEqual(
            metadata["effective_configuration"],
            CANDIDATE,
        )

        self.assertEqual(
            metadata["model"],
            MODEL,
        )

        self.assertFalse(
            metadata["automatic_fallback_enabled"]
        )

        self.assertFalse(
            metadata["fallback_used"]
        )

        integrity = metadata["concept_integrity"]

        self.assertTrue(integrity["valid"])

        self.assertEqual(
            integrity["concept_retention"],
            1.0,
        )

        self.assertEqual(
            integrity["retained_concepts"],
            4,
        )

    def test_original_input_is_preserved(self):
        original = deepcopy(self.summary)

        with patch(
            GENERATION_TARGET,
            return_value=build_test_response(),
        ):
            group_lecture_topics(
                self.summary,
                self.client,
                MODEL,
                configuration=CANDIDATE,
            )

        self.assertEqual(
            self.summary,
            original,
        )

    def test_all_classifications_are_preserved(self):
        with patch(
            GENERATION_TARGET,
            return_value=build_test_response(),
        ):
            result = group_lecture_topics(
                self.summary,
                self.client,
                MODEL,
                configuration=CANDIDATE,
            )

        classifications = [
            concept["classification"]
            for section in result["sections"]
            for concept in section["concepts"]
        ]

        self.assertCountEqual(
            classifications,
            [
                "explained",
                "explained",
                "mentioned",
                "uncertain",
            ],
        )

    def test_timestamp_hidden_and_restored(self):
        with patch(
            GENERATION_TARGET,
            return_value=build_test_response(),
        ) as generate:

            result = group_lecture_topics(
                self.summary,
                self.client,
                MODEL,
                configuration=CANDIDATE,
            )

        prompt = generate.call_args.kwargs["prompt"]

        payload = prompt.split(
            "LECTURE CONCEPTS:",
            1,
        )[1].strip()

        records = json.loads(payload)

        for record in records:
            self.assertEqual(
                set(record),
                {
                    "concept_id",
                    "concept",
                    "explanation",
                },
            )

        timestamps = [
            concept["timestamp"]
            for section in result["sections"]
            for concept in section["concepts"]
        ]

        self.assertEqual(
            timestamps,
            [
                "00:01:00",
                "00:02:00",
                "00:06:00",
                "00:07:00",
            ],
        )

    def test_empty_input_requires_no_generation(self):
        empty_summary = {
            "chunk_count": 0,
            "total_concepts": 0,
            "explained_concepts": [],
            "mentioned_concepts": [],
            "uncertain_concepts": [],
        }

        with patch(
            GENERATION_TARGET
        ) as generate:

            result = group_lecture_topics(
                empty_summary,
                self.client,
                MODEL,
                configuration=CANDIDATE,
            )

        generate.assert_not_called()

        self.assertEqual(
            result["sections"],
            [],
        )

        self.assertEqual(
            result["total_concepts"],
            0,
        )

        self.assertIsNone(
            result["production_metadata"][
                "concept_integrity"
            ]["concept_retention"]
        )


class TestConceptIntegrity(unittest.TestCase):

    def setUp(self):
        self.summary = build_test_summary()

        self.index = build_concept_index(
            deepcopy(self.summary)
        )

        self.result = build_valid_result(
            self.summary
        )

    def assert_invalid(self):
        with self.assertRaises(
            ConceptIntegrityError
        ):
            validate_concept_integrity(
                self.result,
                self.index,
            )

    def test_valid_complete_records(self):
        integrity = validate_concept_integrity(
            self.result,
            self.index,
        )

        self.assertTrue(
            integrity["valid"]
        )

        self.assertEqual(
            integrity["concept_retention"],
            1.0,
        )

        self.assertEqual(
            integrity["modified_concept_records"],
            0,
        )

    def test_missing_concept(self):
        self.result["sections"][0][
            "concepts"
        ].pop()

        self.result["sections"][0][
            "concept_count"
        ] -= 1

        self.result["total_concepts"] -= 1

        self.assert_invalid()

    def test_unknown_concept(self):
        self.result["sections"][0][
            "concepts"
        ][0]["concept_id"] = "C999"

        self.assert_invalid()

    def test_duplicate_concept(self):
        concept = deepcopy(
            self.result["sections"][0][
                "concepts"
            ][0]
        )

        self.result["sections"][1][
            "concepts"
        ].append(concept)

        self.result["sections"][1][
            "concept_count"
        ] += 1

        self.result["total_concepts"] += 1

        self.assert_invalid()

    def test_modified_explanation(self):
        self.result["sections"][0][
            "concepts"
        ][0]["explanation"] = "Modified explanation"

        self.assert_invalid()

    def test_modified_timestamp(self):
        self.result["sections"][0][
            "concepts"
        ][0]["timestamp"] = "00:59:59"

        self.assert_invalid()

    def test_modified_classification(self):
        self.result["sections"][0][
            "concepts"
        ][0]["classification"] = "uncertain"

        self.assert_invalid()

    def test_modified_evidence_timestamp(self):
        self.result["sections"][0][
            "concepts"
        ][0]["evidence_timestamp"] = "00:59:59"

        self.assert_invalid()

    def test_invalid_sections_type(self):
        self.result["sections"] = None

        self.assert_invalid()

    def test_empty_section(self):
        self.result["sections"][0][
            "concepts"
        ] = []

        self.result["sections"][0][
            "concept_count"
        ] = 0

        self.assert_invalid()

    def test_incorrect_section_count(self):
        self.result["section_count"] = 999

        self.assert_invalid()

    def test_incorrect_concept_counts(self):
        original = deepcopy(self.result)

        with self.subTest(count="section"):
            self.result["sections"][0][
                "concept_count"
            ] = 999

            self.assert_invalid()

        self.result = original

        with self.subTest(count="total"):
            self.result["total_concepts"] = 999

            self.assert_invalid()


class TestProductionFailureHandling(unittest.TestCase):

    def setUp(self):
        self.summary = build_test_summary()
        self.client = Mock()

    def test_invalid_model_response_is_rejected(self):
        invalid_response = {
            "sections": [
                {
                    "title": "Invalid section",
                    "concept_ids": ["C001"],
                },
            ],
        }

        with patch(
            GENERATION_TARGET,
            return_value=invalid_response,
        ) as generate:

            with self.assertRaises(ValueError):
                group_lecture_topics(
                    self.summary,
                    self.client,
                    MODEL,
                    configuration=CANDIDATE,
                )

        generate.assert_called_once()

    def test_service_failure_does_not_trigger_fallback(self):
        simulated_error = RuntimeError(
            "Simulated service failure"
        )

        with patch(
            GENERATION_TARGET,
            side_effect=simulated_error,
        ) as generate:

            with self.assertRaises(RuntimeError):
                group_lecture_topics(
                    self.summary,
                    self.client,
                    MODEL,
                    configuration=CANDIDATE,
                )

        generate.assert_called_once()

    def test_unexpected_effective_configuration(self):
        result = build_valid_result(
            self.summary,
            configuration=BASELINE,
        )

        with patch(
            DISCOVERY_TARGET,
            return_value=result,
        ):
            with self.assertRaises(
                ProductionGroupingError
            ):
                group_lecture_topics(
                    self.summary,
                    self.client,
                    MODEL,
                    configuration=CANDIDATE,
                )

    def test_unexpected_effective_model(self):
        result = build_valid_result(
            self.summary,
            model="unexpected-model",
        )

        with patch(
            DISCOVERY_TARGET,
            return_value=result,
        ):
            with self.assertRaises(
                ProductionGroupingError
            ):
                group_lecture_topics(
                    self.summary,
                    self.client,
                    MODEL,
                    configuration=CANDIDATE,
                )

    def test_invalid_summary_type(self):
        with patch(
            DISCOVERY_TARGET
        ) as discover:

            with self.assertRaises(ValueError):
                group_lecture_topics(
                    None,
                    self.client,
                    MODEL,
                    configuration=CANDIDATE,
                )

        discover.assert_not_called()

    def test_invalid_model_name(self):
        with patch(
            DISCOVERY_TARGET
        ) as discover:

            for model in ("", " ", None):

                with self.subTest(model=model):

                    with self.assertRaises(ValueError):
                        group_lecture_topics(
                            self.summary,
                            self.client,
                            model,
                            configuration=CANDIDATE,
                        )

        discover.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
