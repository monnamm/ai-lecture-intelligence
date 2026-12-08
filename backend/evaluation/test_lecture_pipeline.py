
import json
import unittest

from copy import deepcopy
from unittest.mock import Mock, patch

from lecture_pipeline import (
    process_lecture,
    LecturePipelineError,
    prepare_transcript_segments,
    validate_classification,
)

from lecture_summariser import (
    AIServiceUnavailableError,
)


MODEL = "gemini-3.5-flash-lite"

CANDIDATE = "v3_timestamp_hidden"
BASELINE = "v1_baseline"


def build_segments():
    return [
        {
            "timestamp": "00:00:30",
            "start_seconds": 30,
            "text": "אוטומט סופי הוא מודל חישובי.",
        },
        {
            "timestamp": "00:02:00",
            "start_seconds": 120,
            "text": "מעבר בין מצבים תלוי בקלט.",
        },
        {
            "timestamp": "00:04:30",
            "start_seconds": 270,
            "text": "נבחן את פונקציית המעברים.",
        },
        {
            "timestamp": "00:05:30",
            "start_seconds": 330,
            "text": "נחזור על מעבר בין מצבים.",
        },
        {
            "timestamp": "00:07:00",
            "start_seconds": 420,
            "text": "נשתמש בהוכחה באינדוקציה.",
        },
        {
            "timestamp": "00:09:30",
            "start_seconds": 570,
            "text": "נדון בבסיס האינדוקציה.",
        },
    ]


def build_chunk_summaries():
    return [
        {
            "lecture_summary": (
                "הגדרת אוטומט סופי ומעברים."
            ),
            "key_concepts": [
                {
                    "concept": "אוטומט סופי",
                    "explanation": (
                        "מודל חישובי בעל מספר סופי של מצבים."
                    ),
                    "timestamp": "00:00:30",
                },
                {
                    "concept": "מעבר בין מצבים",
                    "explanation": (
                        "מעבר בין מצבים בהתאם לסמל הקלט."
                    ),
                    "timestamp": "00:02:00",
                },
            ],
        },
        {
            "lecture_summary": (
                "חזרה על מעברים והצגת אינדוקציה."
            ),
            "key_concepts": [
                {
                    "concept": "מעבר בין מצבים",
                    "explanation": (
                        "מעבר בין מצבים בהתאם לסמל הקלט."
                    ),
                    "timestamp": "00:05:30",
                },
                {
                    "concept": "הוכחה באינדוקציה",
                    "explanation": (
                        "שיטת הוכחה המבוססת על בסיס וצעד."
                    ),
                    "timestamp": "00:07:00",
                },
            ],
        },
    ]


def build_grouping_response():
    return {
        "sections": [
            {
                "title": "אוטומטים סופיים",
                "concept_ids": ["C001", "C002"],
            },
            {
                "title": "אינדוקציה מתמטית",
                "concept_ids": ["C003"],
            },
        ],
    }



def mock_classification(
    concept,
    transcript,
    expected_model,
    *,
    telemetry=None,
):
    if expected_model != MODEL:
        raise AssertionError(
            "Unexpected classification model."
        )

    classification = "explained"

    if concept["concept"] == "הוכחה באינדוקציה":
        classification = "mentioned"

    if telemetry is not None:
        telemetry.record_operation_started()
        telemetry.record_attempt(1)
        telemetry.record_success(1)

    return {
        "concept": concept["concept"],
        "timestamp": concept["timestamp"],
        "classification": classification,
        "reasoning": "Simulated classification.",
        "evidence_timestamp": concept["timestamp"],
    }



class PipelineTestCase(unittest.TestCase):

    def setUp(self):
        self.segments = build_segments()
        self.summaries = build_chunk_summaries()

        self.environment = self.start_patch(
            patch.dict(
                "os.environ",
                {
                    "GEMINI_MODEL": MODEL,
                    "TOPIC_GROUPING_CONFIGURATION": CANDIDATE,
                },
            )
        )

        self.client = self.start_patch(
            patch(
                "lecture_pipeline.create_pipeline_client",
                return_value=Mock(),
            )
        )

        self.summarise = self.start_patch(
            patch(
                "lecture_pipeline.summarise_lecture",
                side_effect=deepcopy(self.summaries),
            )
        )

        self.classify = self.start_patch(
            patch(
                "lecture_pipeline.classify_concept_for_pipeline",
                side_effect=mock_classification,
            )
        )

        self.generate = self.start_patch(
            patch(
                "lecture_summariser.generate_json_response",
                return_value=build_grouping_response(),
            )
        )

    def start_patch(self, patcher):
        mocked = patcher.start()
        self.addCleanup(patcher.stop)
        return mocked

    def run_pipeline(self, **kwargs):
        return process_lecture(
            self.segments,
            **kwargs,
        )

    def assert_failure_stage(self, stage, **kwargs):
        with self.assertRaises(
            LecturePipelineError
        ) as context:

            self.run_pipeline(**kwargs)

        self.assertEqual(
            context.exception.stage,
            stage,
        )

        return context.exception

    @staticmethod
    def flatten_concepts(result):
        return [
            concept
            for section in result["sections"]
            for concept in section["concepts"]
        ]


class TestSuccessfulPipeline(PipelineTestCase):

    def test_complete_pipeline(self):
        result = self.run_pipeline()

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["chunk_count"], 2)
        self.assertEqual(result["total_concepts"], 3)
        self.assertEqual(result["section_count"], 2)
        self.assertEqual(result["model"], MODEL)
        self.assertEqual(
            result["configuration"],
            CANDIDATE,
        )

    def test_original_transcript_unchanged(self):
        original = deepcopy(self.segments)

        self.run_pipeline()

        self.assertEqual(self.segments, original)

    def test_chunk_summaries_preserved(self):
        result = self.run_pipeline()

        self.assertEqual(
            len(result["chunk_summaries"]),
            2,
        )

        for observed, expected in zip(
            result["chunk_summaries"],
            self.summaries,
        ):
            self.assertEqual(
                observed["lecture_summary"],
                expected["lecture_summary"],
            )

            self.assertEqual(
                observed["key_concepts"],
                expected["key_concepts"],
            )

    def test_duplicate_concept_removed(self):
        result = self.run_pipeline()

        metadata = result["processing_metadata"]

        self.assertEqual(
            metadata["extracted_concept_count"],
            4,
        )

        self.assertEqual(
            metadata["merged_concept_count"],
            3,
        )

        self.assertEqual(
            metadata["removed_duplicate_count"],
            1,
        )

        names = [
            concept["concept"]
            for concept in self.flatten_concepts(result)
        ]

        self.assertEqual(
            names.count("מעבר בין מצבים"),
            1,
        )

    def test_earliest_duplicate_retained(self):
        result = self.run_pipeline()

        concept = next(
            concept
            for concept in self.flatten_concepts(result)
            if concept["concept"] == "מעבר בין מצבים"
        )

        self.assertEqual(
            concept["timestamp"],
            "00:02:00",
        )

        self.assertEqual(
            concept["source_chunk"],
            1,
        )

        self.assertEqual(
            concept["explanation"],
            self.summaries[0]["key_concepts"][1][
                "explanation"
            ],
        )

    def test_classification_counts(self):
        result = self.run_pipeline()

        self.assertEqual(
            result["classification_counts"],
            {
                "explained": 2,
                "mentioned": 1,
                "uncertain": 0,
            },
        )

    def test_source_chunk_classification_context(self):
        self.run_pipeline()

        calls = self.classify.call_args_list

        self.assertEqual(len(calls), 3)

        for call in calls:
            concept = call.args[0]
            transcript = call.args[1]

            self.assertIn(
                f"[{concept['timestamp']}]",
                transcript,
            )

            if concept["source_chunk"] == 1:
                self.assertNotIn(
                    "[00:07:00]",
                    transcript,
                )

            else:
                self.assertNotIn(
                    "[00:00:30]",
                    transcript,
                )

    def test_concept_records_preserved(self):
        result = self.run_pipeline()

        expected = [
            self.summaries[0]["key_concepts"][0],
            self.summaries[0]["key_concepts"][1],
            self.summaries[1]["key_concepts"][1],
        ]

        observed = self.flatten_concepts(result)

        self.assertEqual(len(observed), len(expected))

        for concept, original in zip(
            observed,
            expected,
        ):
            for key in (
                "concept",
                "explanation",
                "timestamp",
            ):
                self.assertEqual(
                    concept[key],
                    original[key],
                )

        self.assertTrue(
            result["validation"][
                "concept_integrity"
            ]["valid"]
        )

    def test_all_timestamps_valid(self):
        result = self.run_pipeline()

        validation = result["validation"]

        self.assertTrue(
            validation["all_concept_timestamps_valid"]
        )

        self.assertTrue(
            validation[
                "all_non_null_evidence_timestamps_valid"
            ]
        )

        self.assertEqual(
            validation["validated_concepts"],
            3,
        )

        self.assertEqual(
            validation["missing_evidence_count"],
            0,
        )


    def test_missing_evidence_preserved(self):
        def classify_without_evidence(
            concept,
            transcript,
            expected_model,
            *,
            telemetry=None,
        ):
            result = mock_classification(
                concept,
                transcript,
                expected_model,
                telemetry=telemetry,
            )

            result["evidence_timestamp"] = None

            return result

        self.classify.side_effect = (
            classify_without_evidence
        )

        result = self.run_pipeline()

        self.assertEqual(
            result["validation"][
                "missing_evidence_count"
            ],
            3,
        )

        for concept in self.flatten_concepts(result):
            self.assertIsNone(
                concept["evidence_timestamp"]
            )


    def test_logical_operation_counts(self):
        result = self.run_pipeline()

        metadata = result["processing_metadata"]

        self.assertEqual(
            metadata["summarisation_operations"],
            2,
        )

        self.assertEqual(
            metadata["classification_operations"],
            3,
        )

        self.assertEqual(
            metadata["topic_grouping_operations"],
            1,
        )

        self.assertEqual(
            self.summarise.call_count,
            2,
        )

        self.assertEqual(
            self.classify.call_count,
            3,
        )

        self.generate.assert_called_once()

        self.client.assert_called_once()

        self.assertFalse(
            metadata["cache_enabled"]
        )

    def test_processing_timings(self):
        result = self.run_pipeline()

        metadata = result["processing_metadata"]

        timings = metadata[
            "stage_timings_seconds"
        ]

        self.assertEqual(
            set(timings),
            {
                "input_validation",
                "model_configuration",
                "chunking",
                "chunk_summarisation",
                "concept_merging",
                "concept_classification",
                "concept_organisation",
                "topic_grouping",
                "final_validation",
            },
        )

        for duration in timings.values():
            self.assertGreaterEqual(duration, 0)

        self.assertGreaterEqual(
            metadata["total_processing_time_seconds"],
            0,
        )

    def test_json_serialisable_output(self):
        result = self.run_pipeline()

        serialised = json.dumps(
            result,
            ensure_ascii=False,
        )

        self.assertEqual(
            json.loads(serialised),
            result,
        )

    def test_explicit_baseline_rollback(self):
        result = self.run_pipeline(
            configuration=BASELINE,
        )

        self.assertEqual(
            result["configuration"],
            BASELINE,
        )

        metadata = result[
            "processing_metadata"
        ]["topic_grouping"]

        self.assertEqual(
            metadata["effective_configuration"],
            BASELINE,
        )

        self.assertFalse(
            metadata["fallback_used"]
        )

    def test_candidate_timestamp_isolation(self):
        result = self.run_pipeline()

        prompt = self.generate.call_args.kwargs[
            "prompt"
        ]

        payload = prompt.split(
            "LECTURE CONCEPTS:",
            1,
        )[1].strip()

        records = json.loads(payload)

        self.assertEqual(len(records), 3)

        for record in records:
            self.assertEqual(
                set(record),
                {
                    "concept_id",
                    "concept",
                    "explanation",
                },
            )

        for concept in self.flatten_concepts(result):
            self.assertIn(
                "timestamp",
                concept,
            )


class TestPipelineInputValidation(PipelineTestCase):

    def assert_no_ai_operations(self):
        self.client.assert_not_called()
        self.summarise.assert_not_called()
        self.classify.assert_not_called()
        self.generate.assert_not_called()

    def test_empty_transcript(self):
        self.segments = []

        self.assert_failure_stage(
            "input_validation"
        )

        self.assert_no_ai_operations()

    def test_invalid_segment_type(self):
        self.segments = ["invalid"]

        self.assert_failure_stage(
            "input_validation"
        )

        self.assert_no_ai_operations()

    def test_timestamp_seconds_mismatch(self):
        self.segments[0]["start_seconds"] = 999

        self.assert_failure_stage(
            "input_validation"
        )

        self.assert_no_ai_operations()

    def test_invalid_timestamp(self):
        self.segments[0]["timestamp"] = "00:99:00"

        self.assert_failure_stage(
            "input_validation"
        )

        self.assert_no_ai_operations()

    def test_multiline_segment(self):
        self.segments[0]["text"] = (
            "First line\nSecond line"
        )

        self.assert_failure_stage(
            "input_validation"
        )

        self.assert_no_ai_operations()

    def test_invalid_chunk_duration(self):
        for value in (0, -1, True, 2.5):
            with self.subTest(value=value):
                self.assert_failure_stage(
                    "input_validation",
                    chunk_minutes=value,
                )

        self.assert_no_ai_operations()

    def test_invalid_merge_window(self):
        for value in (-1, True, 1.5):
            with self.subTest(value=value):
                self.assert_failure_stage(
                    "input_validation",
                    merge_window_seconds=value,
                )

        self.assert_no_ai_operations()

    def test_invalid_configuration(self):
        self.assert_failure_stage(
            "input_validation",
            configuration="v2_semantic_first",
        )

        self.assert_no_ai_operations()

    def test_missing_model_configuration(self):
        with patch(
            "lecture_pipeline.resolve_pipeline_model",
            side_effect=ValueError(
                "Model missing"
            ),
        ):
            self.assert_failure_stage(
                "model_configuration"
            )

        self.assert_no_ai_operations()


class TestPipelineFailureHandling(PipelineTestCase):

    def test_invalid_summary_schema(self):
        self.summarise.side_effect = None

        self.summarise.return_value = {
            "lecture_summary": "Invalid summary",
            "key_concepts": [],
        }

        self.assert_failure_stage(
            "chunk_summarisation"
        )

        self.classify.assert_not_called()
        self.generate.assert_not_called()

    def test_invalid_summary_timestamp(self):
        summaries = deepcopy(self.summaries)

        summaries[0]["key_concepts"][0][
            "timestamp"
        ] = "00:59:59"

        self.summarise.side_effect = summaries

        self.assert_failure_stage(
            "chunk_summarisation"
        )

        self.classify.assert_not_called()
        self.generate.assert_not_called()

    def test_cross_chunk_timestamp_rejected(self):
        summaries = deepcopy(self.summaries)

        summaries[0]["key_concepts"][0][
            "timestamp"
        ] = "00:07:00"

        self.summarise.side_effect = summaries

        self.assert_failure_stage(
            "chunk_summarisation"
        )

        self.classify.assert_not_called()

    def test_summarisation_service_failure(self):
        self.summarise.side_effect = (
            AIServiceUnavailableError(
                "Simulated overload"
            )
        )

        error = self.assert_failure_stage(
            "chunk_summarisation"
        )

        self.assertIsInstance(
            error.__cause__,
            AIServiceUnavailableError,
        )

        self.summarise.assert_called_once()
        self.classify.assert_not_called()
        self.generate.assert_not_called()

    def test_invalid_classification(self):
        def invalid_classification(
            concept,
            transcript,
            expected_model,
            *,
            telemetry=None,
        ):
            result = mock_classification(
                concept,
                transcript,
                expected_model,
                telemetry=telemetry,
            )

            result["classification"] = "invalid"

            return result

        self.classify.side_effect = (
            invalid_classification
        )

        error = self.assert_failure_stage(
            "concept_classification"
        )

        self.assertIsInstance(
            error.__cause__,
            ValueError,
        )

        self.generate.assert_not_called()

    def test_invalid_evidence_timestamp(self):
        def invalid_evidence(
            concept,
            transcript,
            expected_model,
            *,
            telemetry=None,
        ):
            result = mock_classification(
                concept,
                transcript,
                expected_model,
                telemetry=telemetry,
            )

            result["evidence_timestamp"] = (
                "00:59:59"
            )

            return result

        self.classify.side_effect = invalid_evidence

        error = self.assert_failure_stage(
            "concept_classification"
        )

        self.assertIsInstance(error.__cause__, ValueError)

        self.generate.assert_not_called()

    def test_classification_failure(self):
        self.classify.side_effect = RuntimeError(
            "Simulated classification failure"
        )

        self.assert_failure_stage(
            "concept_classification"
        )

        self.classify.assert_called_once()
        self.generate.assert_not_called()

    def test_invalid_topic_grouping(self):
        self.generate.return_value = {
            "sections": [
                {
                    "title": "Incomplete section",
                    "concept_ids": ["C001"],
                },
            ],
        }

        self.assert_failure_stage(
            "topic_grouping"
        )

        self.generate.assert_called_once()

    def test_grouping_service_failure(self):
        self.generate.side_effect = (
            AIServiceUnavailableError(
                "Simulated grouping overload"
            )
        )

        error = self.assert_failure_stage(
            "topic_grouping"
        )

        self.assertIsInstance(
            error.__cause__,
            AIServiceUnavailableError,
        )

        self.generate.assert_called_once()

    def test_corrupted_merge_count(self):
        with patch(
            "lecture_pipeline.merge_chunk_summaries",
            return_value={
                "chunk_count": 2,
                "concept_count": 999,
                "key_concepts": [],
            },
        ):
            self.assert_failure_stage(
                "concept_merging"
            )

        self.classify.assert_not_called()
        self.generate.assert_not_called()

    def test_corrupted_organisation_count(self):
        with patch(
            "lecture_pipeline.organise_concepts",
            return_value={
                "total_concepts": 999,
                "explained_concepts": [],
                "mentioned_concepts": [],
                "uncertain_concepts": [],
            },
        ):
            self.assert_failure_stage(
                "concept_organisation"
            )

        self.generate.assert_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
