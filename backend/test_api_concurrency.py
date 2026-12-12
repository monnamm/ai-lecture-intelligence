import unittest

from concurrent.futures import ThreadPoolExecutor
from threading import Event
from unittest.mock import patch
from uuid import uuid4

from fastapi import HTTPException
from fastapi.testclient import TestClient

from main import app

from lecture_concurrency import (
    exclusive_ai_processing,
    is_ai_processing_active,
)


class APIConcurrencyTests(unittest.TestCase):

    def setUp(self):
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

        self.lecture_a = str(uuid4())
        self.lecture_b = str(uuid4())

        self.records = {
            lecture_id: {
                "id": lecture_id,
                "lecture_title": title,
                "language": "en",
                "original_transcript": (
                    "[00:00:05] Example concept"
                ),
                "segment_count": 1,
                "segments": [
                    {
                        "timestamp": "00:00:05",
                        "start_seconds": 5,
                        "text": "Example concept",
                    }
                ],
            }
            for lecture_id, title in [
                (self.lecture_a, "Synthetic lecture A"),
                (self.lecture_b, "Synthetic lecture B"),
            ]
        }

        self.fake_guide = {
            "status": "success",
            "synthetic": True,
        }

        self.fake_summary = {
            "lecture_summary": "Synthetic summary",
            "key_concepts": [
                {
                    "concept": "Example",
                    "explanation": "Synthetic explanation",
                    "timestamp": "00:00:05",
                }
            ],
        }

        self.start_patch(
            "main.get_transcript",
            side_effect=self.get_record,
        )

        self.pipeline = self.start_patch(
            "main.process_lecture",
            return_value=self.fake_guide,
        )

        self.summariser = self.start_patch(
            "main.summarise_lecture",
            return_value=self.fake_summary,
        )

        self.assertFalse(
            is_ai_processing_active()
        )

    def start_patch(self, target, **kwargs):
        patcher = patch(target, **kwargs)
        mocked = patcher.start()
        self.addCleanup(patcher.stop)
        return mocked

    def get_record(self, transcript_id):
        if transcript_id not in self.records:
            raise HTTPException(
                status_code=404,
                detail="Transcript not found",
            )

        return self.records[transcript_id]

    def guide_url(self, lecture_id):
        return f"/transcripts/{lecture_id}/study-guide"

    def summary_url(self, lecture_id):
        return f"/transcripts/{lecture_id}/summarise"

    def eligibility_url(self, lecture_id):
        return (
            f"/transcripts/{lecture_id}"
            "/processing-eligibility"
        )

    def assert_conflict(self, response):
        self.assertEqual(
            response.status_code,
            409,
            response.text,
        )

        self.assertEqual(
            response.json()["detail"]["code"],
            "ai_processing_busy",
        )

        self.assertNotIn(
            "Retry-After",
            response.headers,
        )

    def test_study_guide_rejected_while_busy(self):
        with exclusive_ai_processing():
            response = self.client.post(
                self.guide_url(self.lecture_a)
            )

            self.assert_conflict(response)

            self.assertTrue(
                is_ai_processing_active()
            )

        self.pipeline.assert_not_called()
        self.summariser.assert_not_called()

    def test_legacy_summary_rejected_while_busy(self):
        with exclusive_ai_processing():
            response = self.client.post(
                self.summary_url(self.lecture_a)
            )

            self.assert_conflict(response)

        self.pipeline.assert_not_called()
        self.summariser.assert_not_called()

    def test_eligibility_remains_available_while_busy(self):
        with exclusive_ai_processing():
            response = self.client.get(
                self.eligibility_url(self.lecture_a)
            )

            self.assertEqual(
                response.status_code,
                200,
                response.text,
            )

            self.assertTrue(
                response.json()["eligible"]
            )

        self.pipeline.assert_not_called()
        self.summariser.assert_not_called()

    def test_successful_generation_releases_lock(self):
        response = self.client.post(
            self.guide_url(self.lecture_a)
        )

        self.assertEqual(
            response.status_code,
            200,
            response.text,
        )

        self.pipeline.assert_called_once()

        self.assertFalse(
            is_ai_processing_active()
        )

        response = self.client.post(
            self.guide_url(self.lecture_b)
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.pipeline.call_count, 2)

    def test_failed_generation_releases_lock(self):
        self.pipeline.side_effect = RuntimeError(
            "Synthetic pipeline failure"
        )

        response = self.client.post(
            self.guide_url(self.lecture_a)
        )

        self.assertGreaterEqual(
            response.status_code,
            500,
        )

        self.assertFalse(
            is_ai_processing_active()
        )

        self.pipeline.side_effect = None

        response = self.client.post(
            self.guide_url(self.lecture_b)
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.pipeline.call_count, 2)

    def test_failed_summary_releases_lock(self):
        self.summariser.side_effect = RuntimeError(
            "Synthetic summary failure"
        )

        response = self.client.post(
            self.summary_url(self.lecture_a)
        )

        self.assertEqual(response.status_code, 502)

        self.assertFalse(
            is_ai_processing_active()
        )

        self.summariser.side_effect = None

        response = self.client.post(
            self.summary_url(self.lecture_b)
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.summariser.call_count, 2)

    def assert_overlapping_requests(
        self,
        first_url,
        second_url,
        first_mock,
        first_result,
    ):
        started = Event()
        release = Event()

        def delayed_processing(*args, **kwargs):
            started.set()

            if not release.wait(timeout=10):
                raise TimeoutError(
                    "Test processing was not released"
                )

            return first_result

        first_mock.side_effect = delayed_processing

        def request(url):
            with TestClient(app) as client:
                return client.post(url)

        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(
                request,
                first_url,
            )

            try:
                self.assertTrue(
                    started.wait(timeout=5)
                )

                second = pool.submit(
                    request,
                    second_url,
                )

                rejected = second.result(timeout=3)

                self.assert_conflict(rejected)

                self.assertTrue(
                    is_ai_processing_active()
                )

                self.assertEqual(
                    self.pipeline.call_count
                    + self.summariser.call_count,
                    1,
                )

            finally:
                release.set()

            accepted = first.result(timeout=5)

        self.assertEqual(
            accepted.status_code,
            200,
            accepted.text,
        )

        self.assertFalse(
            is_ai_processing_active()
        )

    def test_concurrent_same_lecture_rejected(self):
        self.assert_overlapping_requests(
            self.guide_url(self.lecture_a),
            self.guide_url(self.lecture_a),
            self.pipeline,
            self.fake_guide,
        )

    def test_concurrent_different_lecture_rejected(self):
        self.assert_overlapping_requests(
            self.guide_url(self.lecture_a),
            self.guide_url(self.lecture_b),
            self.pipeline,
            self.fake_guide,
        )

    def test_summary_cannot_bypass_active_study_guide(self):
        self.assert_overlapping_requests(
            self.guide_url(self.lecture_a),
            self.summary_url(self.lecture_b),
            self.pipeline,
            self.fake_guide,
        )

    def test_study_guide_cannot_bypass_active_summary(self):
        self.assert_overlapping_requests(
            self.summary_url(self.lecture_a),
            self.guide_url(self.lecture_b),
            self.summariser,
            self.fake_summary,
        )

    def test_invalid_lecture_does_not_acquire_lock(self):
        response = self.client.post(
            self.guide_url(str(uuid4()))
        )

        self.assertEqual(response.status_code, 404)

        self.assertFalse(
            is_ai_processing_active()
        )

        self.pipeline.assert_not_called()
        self.summariser.assert_not_called()

    def test_processing_limit_does_not_acquire_lock(self):
        self.records[self.lecture_a][
            "original_transcript"
        ] = "x" * 200001

        response = self.client.post(
            self.guide_url(self.lecture_a)
        )

        self.assertEqual(
            response.status_code,
            413,
            response.text,
        )

        self.assertFalse(
            is_ai_processing_active()
        )

        self.pipeline.assert_not_called()
        self.summariser.assert_not_called()


if __name__ == "__main__":
    unittest.main()
