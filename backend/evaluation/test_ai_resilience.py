"""Offline tests of production classification retries and telemetry."""
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch
from copy import deepcopy

from google.genai.errors import ClientError, ServerError
from ai_resilience import execute_with_retry, RetryPolicy
from ai_telemetry import RetryTelemetry
import lecture_pipeline
from evaluation.test_lecture_pipeline import (
    PipelineTestCase, MODEL, mock_classification,
)


def provider_error(code, retry_after=None):
    cls = ServerError if code >= 500 else ClientError
    error = cls(code, {"error": {"code": code, "message": "Simulated error"}})
    if retry_after is not None:
        error.response = SimpleNamespace(headers={"Retry-After": str(retry_after)})
    return error


class TestRetryExecutor(unittest.TestCase):
    def setUp(self):
        self.telemetry = RetryTelemetry()
        self.waits = []

    def execute(self, operation, **kwargs):
        return execute_with_retry(operation, operation_name="offline_test",
                                  telemetry=self.telemetry,
                                  sleep_function=self.waits.append, **kwargs)

    def test_immediate_success(self):
        self.assertEqual(self.execute(lambda: 42), 42)
        self.assertEqual(self.telemetry.snapshot()["immediate_successes"], 1)
        self.assertEqual(self.waits, [])

    def test_retryable_codes(self):
        for code in (429, 500, 502, 503, 504):
            with self.subTest(code=code):
                self.setUp()
                op = Mock(side_effect=[provider_error(code), "ok"])
                self.assertEqual(self.execute(op), "ok")
                self.assertEqual(op.call_count, 2)
                self.assertEqual(self.waits, [2.0])
                s = self.telemetry.snapshot()
                self.assertEqual(s["provider_status_counts"], {str(code): 1})
                self.assertEqual(s["recovered_operations"], 1)
                self.assertEqual(s["retry_count"], 1)

    def test_two_retries(self):
        self.execute(Mock(side_effect=[provider_error(503), provider_error(503), True]))
        s = self.telemetry.snapshot()
        self.assertEqual(self.waits, [2.0, 4.0])
        self.assertEqual(s["operation_attempts"], 3)
        self.assertEqual(s["retry_count"], 2)
        self.assertEqual(s["retry_wait_seconds"], 6.0)

    def test_non_retryable_errors(self):
        for error in (provider_error(401), provider_error(400), provider_error(403), ValueError("invalid")):
            with self.subTest(error=type(error).__name__):
                self.setUp()
                op = Mock(side_effect=error)
                with self.assertRaises(type(error)) as caught:
                    self.execute(op)
                self.assertIs(caught.exception, error)
                op.assert_called_once()
                self.assertEqual(self.waits, [])
                self.assertEqual(self.telemetry.snapshot()["failure_reason_counts"], {"non_retryable_error": 1})

    def test_exhaustion(self):
        error = provider_error(503)
        op = Mock(side_effect=error)
        with self.assertRaises(ServerError) as caught:
            self.execute(op)
        self.assertIs(caught.exception, error)
        self.assertEqual(op.call_count, 3)
        self.assertEqual(self.waits, [2.0, 4.0])
        self.assertEqual(self.telemetry.snapshot()["failure_reason_counts"], {"retry_attempts_exhausted": 1})

    def test_retry_after(self):
        self.execute(Mock(side_effect=[provider_error(429, 15), True]))
        self.assertEqual(self.waits, [15.0])

    def test_excessive_retry_after(self):
        op = Mock(side_effect=provider_error(429, 120))
        with self.assertRaises(ClientError):
            self.execute(op)
        op.assert_called_once()
        self.assertEqual(self.waits, [])
        self.assertEqual(self.telemetry.snapshot()["failure_reason_counts"], {"provider_delay_exceeds_limit": 1})

    def test_single_attempt_policy(self):
        op = Mock(side_effect=provider_error(503))
        with self.assertRaises(ServerError):
            self.execute(op, policy=RetryPolicy(max_attempts=1))
        op.assert_called_once()
        self.assertEqual(self.waits, [])

    def test_interrupted_backoff(self):
        with self.assertRaises(KeyboardInterrupt):
            execute_with_retry(Mock(side_effect=provider_error(503)), operation_name="interrupt",
                               telemetry=self.telemetry, sleep_function=Mock(side_effect=KeyboardInterrupt))
        s = self.telemetry.snapshot()
        self.assertEqual(s["incomplete_operations"], 1)
        self.assertEqual(s["retry_wait_seconds"], 0)
        self.assertEqual(s["retry_count"], 0)

    def test_snapshot_isolation(self):
        self.execute(lambda: True)
        self.assertEqual(RetryTelemetry().snapshot()["operations_started"], 0)
        snapshot = self.telemetry.snapshot()
        snapshot["provider_status_counts"]["503"] = 99
        self.assertEqual(self.telemetry.snapshot()["provider_status_counts"], {})
        self.assertIsNone(snapshot["actual_provider_requests"])


class TestPipelineResilience(PipelineTestCase):
    def setUp(self):
        super().setUp()
        # Restore the real adapter; mock only its provider-facing dependency.
        self.do_adapter = self.classify
        # The original adapter was captured before the fixture patched it.
        self.do_adapter.side_effect = REAL_ADAPTER
        self.waits = []
        self.provider = Mock(side_effect=self.successful_classification)
        fake = SimpleNamespace(MODEL=MODEL, classify_concept_depth=self.provider)
        self.start_patch(patch.dict("sys.modules", {"evaluation.concept_depth": fake}))
        import evaluation
        self.start_patch(patch.object(evaluation, "concept_depth", fake, create=True))
        self.start_patch(patch("lecture_pipeline.execute_with_retry", side_effect=self.offline_retry))

    def offline_retry(self, operation, **kwargs):
        return execute_with_retry(operation, sleep_function=self.waits.append, **kwargs)

    def successful_classification(self, concept, transcript, *, max_retries):
        self.assertEqual(max_retries, 1)
        return mock_classification(concept, transcript, MODEL)

    def test_pipeline_recovers(self):
        def classify(*args, **kwargs):
            if self.provider.call_count <= 2:
                raise provider_error(503)
            return self.successful_classification(*args, **kwargs)
        self.provider.side_effect = classify
        result = self.run_pipeline()
        s = result["processing_metadata"]["retry_telemetry"]
        self.assertEqual(result["status"], "success")
        self.assertEqual(s["operations_started"], 3)
        self.assertEqual(s["operation_attempts"], 5)
        self.assertEqual(s["recovered_operations"], 1)
        self.assertEqual(s["successful_operations"], 3)
        self.assertEqual(s["retry_count"], 2)
        self.assertEqual(self.waits, [2.0, 4.0])
        self.assertEqual(self.provider.call_args_list[0], self.provider.call_args_list[1])
        self.assertEqual(self.provider.call_args_list[1], self.provider.call_args_list[2])

    def test_pipeline_exhaustion(self):
        error = provider_error(503)
        self.provider.side_effect = error
        with self.assertLogs("lecture_pipeline", level="ERROR") as logs:
            failure = self.assert_failure_stage("concept_classification")
        self.assertIs(failure.__cause__, error)
        self.assertEqual(self.provider.call_count, 3)
        self.generate.assert_not_called()
        self.assertIn('"retry_attempts_exhausted": 1', " ".join(logs.output))

    def test_pipeline_execution_isolation(self):
        first = self.run_pipeline()
        self.summarise.side_effect = deepcopy(self.summaries)
        second = self.run_pipeline()
        for result in (first, second):
            s = result["processing_metadata"]["retry_telemetry"]
            self.assertEqual(s["operations_started"], 3)
            self.assertEqual(s["operation_attempts"], 3)
            self.assertEqual(s["retry_count"], 0)
        self.assertEqual(self.provider.call_count, 6)


REAL_ADAPTER = lecture_pipeline.classify_concept_for_pipeline

if __name__ == "__main__":
    unittest.main()
