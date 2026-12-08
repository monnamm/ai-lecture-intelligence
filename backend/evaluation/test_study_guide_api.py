
import json
import unittest

from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from fastapi.testclient import TestClient

from main import app

from lecture_pipeline import LecturePipelineError

from lecture_summariser import AIServiceUnavailableError


MODEL = "gemini-3.5-flash-lite"

CANDIDATE = "v3_timestamp_hidden"

TRANSCRIPT = (
    "[00:00:30] אוטומט סופי הוא מודל חישובי.\n"
    "[00:02:00] מעבר בין מצבים תלוי בקלט.\n"
    "[00:05:30] נשתמש בהוכחה באינדוקציה."
)

PRIVATE_ERROR = "PRIVATE_INTERNAL_ERROR_TEST"


def build_mock_study_guide():
    return {
        "pipeline_version": "1.0.0",
        "status": "success",
        "model": MODEL,
        "configuration": CANDIDATE,
        "total_concepts": 2,
        "section_count": 1,
        "sections": [
            {
                "section_id": "S001",
                "title": "אוטומטים סופיים",
                "concept_count": 2,
                "concepts": [
                    {
                        "concept_id": "C001",
                        "concept": "אוטומט סופי",
                        "explanation": "מודל חישובי.",
                        "timestamp": "00:00:30",
                        "classification": "explained",
                    },
                    {
                        "concept_id": "C002",
                        "concept": "מעבר בין מצבים",
                        "explanation": "מעבר בהתאם לקלט.",
                        "timestamp": "00:02:00",
                        "classification": "explained",
                    },
                ],
            },
        ],
    }


class APITestCase(unittest.TestCase):

    def setUp(self):
        self.temporary_directory = TemporaryDirectory()

        self.addCleanup(
            self.temporary_directory.cleanup
        )

        self.root = Path(
            self.temporary_directory.name
        )

        self.storage = (
            self.root / "data" / "transcripts"
        )

        # Redirect main.py's file-relative storage
        # into an isolated temporary directory.

        self.start_patch(
            patch(
                "main.__file__",
                str(self.root / "main.py"),
            )
        )

        self.mock_result = build_mock_study_guide()

        self.pipeline = self.start_patch(
            patch(
                "main.process_lecture",
                return_value=deepcopy(
                    self.mock_result
                ),
            )
        )

        self.basic_summariser = self.start_patch(
            patch(
                "main.summarise_lecture",
                return_value={
                    "lecture_summary": "Test summary",
                    "key_concepts": [],
                },
            )
        )

        self.client = TestClient(
            app,
            raise_server_exceptions=False,
        )

        self.addCleanup(self.client.close)

    def start_patch(self, patcher):
        mocked = patcher.start()

        self.addCleanup(patcher.stop)

        return mocked

    def submit_transcript(
        self,
        transcript=TRANSCRIPT,
        title="API integration lecture",
    ):
        response = self.client.post(
            "/transcripts",
            json={
                "lecture_title": title,
                "language": "he",
                "transcript": transcript,
            },
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        return response.json()["transcript_id"]

    def request_study_guide(self, transcript_id):
        return self.client.post(
            f"/transcripts/{transcript_id}/study-guide"
        )

    def read_record(self, transcript_id):
        path = self.storage / f"{transcript_id}.json"

        return json.loads(
            path.read_text(encoding="utf-8")
        )

    def write_record(self, transcript_id, record):
        path = self.storage / f"{transcript_id}.json"

        path.write_text(
            json.dumps(
                record,
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )

    def assert_pipeline_not_called(self):
        self.pipeline.assert_not_called()

        self.basic_summariser.assert_not_called()


class TestExistingEndpoints(APITestCase):

    def test_health_endpoint(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["status"],
            "ok",
        )

        self.assert_pipeline_not_called()

    def test_transcript_submission(self):
        transcript_id = self.submit_transcript()

        record = self.read_record(transcript_id)

        self.assertEqual(record["id"], transcript_id)

        self.assertEqual(
            record["segment_count"],
            3,
        )

        self.assertEqual(
            record["original_transcript"],
            TRANSCRIPT,
        )

        self.assert_pipeline_not_called()

    def test_transcript_retrieval(self):
        transcript_id = self.submit_transcript()

        response = self.client.get(
            f"/transcripts/{transcript_id}"
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json(),
            self.read_record(transcript_id),
        )

        self.assert_pipeline_not_called()

    def test_txt_upload(self):
        response = self.client.post(
            "/transcripts/upload",
            files={
                "file": (
                    "automata.txt",
                    TRANSCRIPT.encode("utf-8"),
                    "text/plain",
                )
            },
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        transcript_id = response.json()[
            "transcript_id"
        ]

        record = self.read_record(transcript_id)

        self.assertEqual(
            record["lecture_title"],
            "automata",
        )

        self.assertEqual(
            record["segment_count"],
            3,
        )

        self.assert_pipeline_not_called()

    def test_invalid_upload_extension(self):
        response = self.client.post(
            "/transcripts/upload",
            files={
                "file": (
                    "lecture.pdf",
                    b"Invalid file",
                    "application/pdf",
                )
            },
        )

        self.assertEqual(response.status_code, 422)

        self.assert_pipeline_not_called()

    def test_basic_summary_backwards_compatibility(self):
        transcript_id = self.submit_transcript()

        response = self.client.post(
            f"/transcripts/{transcript_id}/summarise"
        )

        self.assertEqual(response.status_code, 200)

        self.assertIn(
            "summary",
            response.json(),
        )

        self.basic_summariser.assert_called_once()

        self.pipeline.assert_not_called()


class TestSuccessfulStudyGuide(APITestCase):

    def test_complete_http_lifecycle(self):
        transcript_id = self.submit_transcript()

        response = self.request_study_guide(
            transcript_id
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        result = response.json()

        self.assertEqual(
            result["transcript_id"],
            transcript_id,
        )

        self.assertEqual(
            result["study_guide"],
            self.mock_result,
        )

        self.pipeline.assert_called_once()

    def test_uploaded_txt_to_study_guide(self):
        upload = self.client.post(
            "/transcripts/upload",
            files={
                "file": (
                    "automata.txt",
                    TRANSCRIPT.encode("utf-8"),
                    "text/plain",
                )
            },
        )

        self.assertEqual(upload.status_code, 200)

        transcript_id = upload.json()[
            "transcript_id"
        ]

        response = self.request_study_guide(
            transcript_id
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["lecture_title"],
            "automata",
        )

        self.pipeline.assert_called_once()

    def test_processing_limits_metadata(self):
        transcript_id = self.submit_transcript()

        result = self.request_study_guide(
            transcript_id
        ).json()

        limits = result["processing_limits"]

        self.assertTrue(limits["valid"])

        self.assertEqual(
            limits["segment_count"],
            3,
        )

        self.assertEqual(
            limits["chunk_count"],
            2,
        )

        self.assertEqual(
            limits["estimated_operations"][
                "maximum_logical_ai_operations"
            ],
            9,
        )

    def test_pipeline_arguments(self):
        transcript_id = self.submit_transcript()

        record = self.read_record(transcript_id)

        self.request_study_guide(transcript_id)

        self.pipeline.assert_called_once_with(
            record["segments"],
            chunk_minutes=5,
        )

    def test_original_storage_unchanged(self):
        transcript_id = self.submit_transcript()

        path = self.storage / f"{transcript_id}.json"

        original = path.read_bytes()

        response = self.request_study_guide(
            transcript_id
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            path.read_bytes(),
            original,
        )

    def test_hebrew_content_preserved(self):
        transcript_id = self.submit_transcript()

        response = self.request_study_guide(
            transcript_id
        )

        sections = response.json()[
            "study_guide"
        ]["sections"]

        self.assertEqual(
            sections[0]["title"],
            "אוטומטים סופיים",
        )

        self.assertEqual(
            sections[0]["concepts"][0]["concept"],
            "אוטומט סופי",
        )

    def test_configuration_not_forwarded_from_request(self):
        transcript_id = self.submit_transcript()

        response = self.client.post(
            f"/transcripts/{transcript_id}/study-guide",
            params={
                "configuration": "v1_baseline",
            },
            json={
                "configuration": "v1_baseline",
            },
        )

        self.assertEqual(response.status_code, 200)

        self.assertEqual(
            response.json()["study_guide"][
                "configuration"
            ],
            CANDIDATE,
        )

        self.assertNotIn(
            "configuration",
            self.pipeline.call_args.kwargs,
        )


class TestStudyGuideInputValidation(APITestCase):

    def test_invalid_transcript_id(self):
        response = self.request_study_guide(
            "invalid-uuid"
        )

        self.assertEqual(response.status_code, 422)

        self.assert_pipeline_not_called()

    def test_unknown_transcript_id(self):
        response = self.request_study_guide(
            str(uuid4())
        )

        self.assertEqual(response.status_code, 404)

        self.assert_pipeline_not_called()

    def test_empty_stored_segments(self):
        transcript_id = self.submit_transcript()

        record = self.read_record(transcript_id)

        record["segments"] = []

        self.write_record(transcript_id, record)

        response = self.request_study_guide(
            transcript_id
        )

        self.assertEqual(response.status_code, 422)

        self.assert_pipeline_not_called()

    def test_invalid_stored_timestamp(self):
        transcript_id = self.submit_transcript()

        record = self.read_record(transcript_id)

        record["segments"][0]["timestamp"] = (
            "00:99:00"
        )

        self.write_record(transcript_id, record)

        response = self.request_study_guide(
            transcript_id
        )

        self.assertEqual(response.status_code, 422)

        self.assert_pipeline_not_called()

    def test_timestamp_seconds_mismatch(self):
        transcript_id = self.submit_transcript()

        record = self.read_record(transcript_id)

        record["segments"][0]["start_seconds"] = 999

        self.write_record(transcript_id, record)

        response = self.request_study_guide(
            transcript_id
        )

        self.assertEqual(response.status_code, 422)

        self.assert_pipeline_not_called()


class TestStudyGuideProcessingLimits(APITestCase):

    def assert_limit_rejection(
        self,
        transcript_id,
        expected_limit,
    ):
        response = self.request_study_guide(
            transcript_id
        )

        self.assertEqual(
            response.status_code,
            413,
            response.text,
        )

        detail = response.json()["detail"]

        self.assertEqual(
            detail["code"],
            "lecture_limit_exceeded",
        )

        self.assertEqual(
            detail["limit"],
            expected_limit,
        )

        self.assertGreater(
            detail["observed"],
            detail["maximum"],
        )

        self.assert_pipeline_not_called()

    def test_excessive_segment_count(self):
        transcript_id = self.submit_transcript()

        record = self.read_record(transcript_id)

        record["segments"] = [
            record["segments"][0]
        ] * 2001

        self.write_record(transcript_id, record)

        self.assert_limit_rejection(
            transcript_id,
            "transcript_segments",
        )

    def test_excessive_original_characters(self):
        transcript_id = self.submit_transcript()

        record = self.read_record(transcript_id)

        record["original_transcript"] = (
            "a" * 200001
        )

        self.write_record(transcript_id, record)

        self.assert_limit_rejection(
            transcript_id,
            "transcript_characters",
        )

    def test_excessive_segment_characters(self):
        transcript_id = self.submit_transcript()

        record = self.read_record(transcript_id)

        record["segments"][0]["text"] = (
            "a" * 200001
        )

        self.write_record(transcript_id, record)

        self.assert_limit_rejection(
            transcript_id,
            "segment_characters",
        )

    def test_excessive_lecture_duration(self):
        transcript_id = self.submit_transcript(
            transcript="[02:00:01] Test concept"
        )

        self.assert_limit_rejection(
            transcript_id,
            "last_timestamp_seconds",
        )

    def test_excessive_chunk_count(self):
        transcript_id = self.submit_transcript()

        # Lower the limit for this isolated test
        # so the two-chunk fixture exceeds it.

        with patch(
            "lecture_processing_limits.MAX_CHUNKS",
            1,
        ):
            self.assert_limit_rejection(
                transcript_id,
                "lecture_chunks",
            )

    def test_excessive_logical_operations(self):
        transcript_id = self.submit_transcript()

        with patch(
            "lecture_processing_limits."
            "MAX_LOGICAL_AI_OPERATIONS",
            8,
        ):
            self.assert_limit_rejection(
                transcript_id,
                "logical_ai_operations",
            )


class TestStudyGuideErrorHandling(APITestCase):

    def request_with_failure(
        self,
        error,
        expected_status,
        expected_code,
    ):
        transcript_id = self.submit_transcript()

        self.pipeline.side_effect = error

        response = self.request_study_guide(
            transcript_id
        )

        self.assertEqual(
            response.status_code,
            expected_status,
            response.text,
        )

        self.assertEqual(
            response.json()["detail"]["code"],
            expected_code,
        )

        self.assertNotIn(
            PRIVATE_ERROR,
            response.text,
        )

        self.pipeline.assert_called_once()

        return response

    def test_pipeline_input_validation_failure(self):
        self.request_with_failure(
            LecturePipelineError(
                "input_validation",
                PRIVATE_ERROR,
            ),
            422,
            "invalid_lecture_input",
        )

    def test_model_configuration_failure(self):
        self.request_with_failure(
            LecturePipelineError(
                "model_configuration",
                PRIVATE_ERROR,
            ),
            500,
            "model_configuration_error",
        )

    def test_summarisation_failure(self):
        self.request_with_failure(
            LecturePipelineError(
                "chunk_summarisation",
                PRIVATE_ERROR,
            ),
            502,
            "ai_processing_failed",
        )

    def test_classification_failure(self):
        self.request_with_failure(
            LecturePipelineError(
                "concept_classification",
                PRIVATE_ERROR,
            ),
            502,
            "ai_processing_failed",
        )

    def test_grouping_failure(self):
        self.request_with_failure(
            LecturePipelineError(
                "topic_grouping",
                PRIVATE_ERROR,
            ),
            502,
            "ai_processing_failed",
        )

    def test_integrity_failure(self):
        self.request_with_failure(
            LecturePipelineError(
                "final_validation",
                PRIVATE_ERROR,
            ),
            500,
            "lecture_pipeline_failed",
        )

    def test_temporary_ai_service_failure(self):
        response = self.request_with_failure(
            AIServiceUnavailableError(
                PRIVATE_ERROR
            ),
            503,
            "ai_service_unavailable",
        )

        self.assertEqual(
            response.headers["Retry-After"],
            "60",
        )

    def test_nested_temporary_ai_failure(self):
        error = LecturePipelineError(
            "topic_grouping",
            PRIVATE_ERROR,
        )

        error.__cause__ = (
            AIServiceUnavailableError(
                PRIVATE_ERROR
            )
        )

        response = self.request_with_failure(
            error,
            503,
            "ai_service_unavailable",
        )

        self.assertEqual(
            response.headers["Retry-After"],
            "60",
        )

    def test_unexpected_internal_failure(self):
        self.request_with_failure(
            RuntimeError(PRIVATE_ERROR),
            500,
            "internal_error",
        )

    def test_corrupted_storage_file(self):
        transcript_id = self.submit_transcript()

        path = self.storage / f"{transcript_id}.json"

        path.write_text(
            "Invalid JSON",
            encoding="utf-8",
        )

        response = self.request_study_guide(
            transcript_id
        )

        self.assertEqual(response.status_code, 500)

        self.assert_pipeline_not_called()


if __name__ == "__main__":
    unittest.main(verbosity=2)
