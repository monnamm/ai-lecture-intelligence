import unittest
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient

from main import app


class ProcessingEligibilityTests(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)
        self.transcript_id = str(uuid4())

        self.url = (
            f"/transcripts/{self.transcript_id}"
            "/processing-eligibility"
        )

        self.record = {
            "id": self.transcript_id,
            "lecture_title": "Synthetic lecture",
            "language": "en",
            "original_transcript": "[00:00:05] Example",
            "segment_count": 1,
            "segments": [
                {
                    "timestamp": "00:00:05",
                    "start_seconds": 5,
                    "text": "Example",
                }
            ],
        }

        self.pipeline = patch(
            "main.process_lecture",
            side_effect=AssertionError(
                "AI pipeline must not be called."
            ),
        ).start()

        self.addCleanup(patch.stopall)

    def tearDown(self):
        self.pipeline.assert_not_called()

    def request_record(self):
        with patch(
            "main.get_transcript",
            return_value=self.record,
        ):
            return self.client.get(self.url)

    def test_eligible_lecture(self):
        response = self.request_record()

        self.assertEqual(response.status_code, 200)

        data = response.json()

        self.assertTrue(data["eligible"])
        self.assertIsNone(data["reason"])
        self.assertEqual(
            data["transcript_id"],
            self.transcript_id,
        )

    def test_operation_estimate(self):
        data = self.request_record().json()
        limits = data["processing_limits"]

        self.assertEqual(limits["chunk_count"], 1)

        self.assertEqual(
            limits["estimated_operations"][
                "maximum_logical_ai_operations"
            ],
            5,
        )

    def test_segment_limit(self):
        self.record["segments"] *= 2001

        data = self.request_record().json()

        self.assertFalse(data["eligible"])
        self.assertEqual(
            data["reason"]["limit"],
            "transcript_segments",
        )
        self.assertEqual(
            data["reason"]["maximum"],
            2000,
        )

    def test_character_limit(self):
        self.record["original_transcript"] = "x" * 200001

        data = self.request_record().json()

        self.assertFalse(data["eligible"])
        self.assertEqual(
            data["reason"]["limit"],
            "transcript_characters",
        )

    def test_duration_limit(self):
        self.record["segments"][0].update({
            "timestamp": "02:00:01",
            "start_seconds": 7201,
        })

        data = self.request_record().json()

        self.assertFalse(data["eligible"])
        self.assertEqual(
            data["reason"]["limit"],
            "last_timestamp_seconds",
        )

    def test_invalid_transcript(self):
        self.record["segments"] = []

        response = self.request_record()
        data = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertFalse(data["eligible"])
        self.assertEqual(
            data["reason"]["code"],
            "invalid_transcript",
        )

    def test_missing_transcript(self):
        with patch(
            "main.get_transcript",
            side_effect=HTTPException(
                status_code=404,
                detail="Transcript not found",
            ),
        ):
            response = self.client.get(self.url)

        self.assertEqual(response.status_code, 404)

    def test_invalid_uuid(self):
        response = self.client.get(
            "/transcripts/invalid-id/processing-eligibility"
        )

        self.assertEqual(response.status_code, 422)

    def test_unexpected_validation_failure(self):
        with patch(
            "main.validate_lecture_processing_limits",
            side_effect=RuntimeError("Private internal error"),
        ):
            response = self.request_record()

        self.assertEqual(response.status_code, 500)
        self.assertNotIn(
            "Private internal error",
            response.text,
        )


if __name__ == "__main__":
    unittest.main()
