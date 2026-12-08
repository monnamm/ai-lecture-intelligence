"""Offline checkpoint accounting tests for live validation."""

import unittest

from evaluation.run_live_lecture_validation import (
    validate_checkpoint_accounting,
)


def build_guide(recovered=(0, 0, 0)):

    expected = {
        "summarisation": 6,
        "classification": 12,
        "topic_grouping": 1,
    }

    stages = {}

    for (stage, total), hits in zip(
        expected.items(), recovered
    ):
        stages[stage] = {
            "recovered": hits,
            "executed": total - hits,
            "saved": total - hits,
        }

    fresh = stages["classification"]["executed"]

    recovery = {
        "enabled": True,
        "checkpoint_version": 1,
        "execution_fingerprint": "a" * 64,
        "stages": stages,
    }

    for key in ("recovered", "executed", "saved"):
        recovery[f"total_{key}"] = sum(
            stage[key] for stage in stages.values()
        )

    return {
        "chunk_count": 6,
        "total_concepts": 12,
        "processing_metadata": {
            "cache_enabled": True,
            "summarisation_operations": 6,
            "classification_operations": 12,
            "topic_grouping_operations": 1,
            "checkpoint_recovery": recovery,
            "retry_telemetry": {
                "scope": "concept_classification",
                "operations_started": fresh,
                "successful_operations": fresh,
                "immediate_successes": fresh,
                "recovered_operations": 0,
                "failed_operations": 0,
                "incomplete_operations": 0,
                "operation_attempts": fresh,
                "retry_count": 0,
                "actual_provider_requests": None,
                "provider_request_counting_enabled": False,
            },
        },
    }


class TestLiveRunnerAccounting(unittest.TestCase):

    def setUp(self):
        self.guide = build_guide()
        self.metadata = self.guide["processing_metadata"]
        self.recovery = self.metadata["checkpoint_recovery"]
        self.retry = self.metadata["retry_telemetry"]

    def validate(self, maximum=25):
        return validate_checkpoint_accounting(
            self.guide, maximum
        )

    def test_cold_execution(self):
        result = self.validate()
        self.assertEqual(result["execution_mode"], "cold")
        self.assertEqual(result["logical_ai_operations"], 19)
        self.assertEqual(result["newly_executed_operations"], 19)
        self.assertEqual(result["recovered_checkpoint_operations"], 0)

    def test_partial_recovery(self):
        result = validate_checkpoint_accounting(
            build_guide((6, 11, 0)), 25
        )
        self.assertEqual(
            result["execution_mode"], "partially_recovered"
        )
        self.assertEqual(result["newly_executed_operations"], 2)
        self.assertEqual(result["recovered_checkpoint_operations"], 17)

    def test_full_recovery(self):
        result = validate_checkpoint_accounting(
            build_guide((6, 12, 1)), 25
        )
        self.assertEqual(
            result["execution_mode"], "fully_recovered"
        )
        self.assertEqual(result["newly_executed_operations"], 0)
        self.assertEqual(result["recovered_checkpoint_operations"], 19)
        self.assertEqual(result["classification_attempts"], 0)

    def test_successful_classification_retry(self):
        self.retry["retry_count"] = 2
        self.retry["operation_attempts"] = 14
        self.retry["immediate_successes"] = 11
        self.retry["recovered_operations"] = 1

        result = self.validate()

        self.assertEqual(result["classification_attempts"], 14)
        self.assertEqual(result["classification_retries"], 2)
        self.assertIsNone(result["actual_provider_requests"])

    def test_disabled_checkpoints(self):
        self.metadata["cache_enabled"] = False
        with self.assertRaises(RuntimeError):
            self.validate()

    def test_disabled_recovery(self):
        self.recovery["enabled"] = False
        with self.assertRaises(RuntimeError):
            self.validate()

    def test_invalid_fingerprint(self):
        self.recovery["execution_fingerprint"] = "invalid"
        with self.assertRaises(RuntimeError):
            self.validate()

    def test_invalid_version(self):
        self.recovery["checkpoint_version"] = 2
        with self.assertRaises(RuntimeError):
            self.validate()

    def test_missing_stage(self):
        del self.recovery["stages"]["classification"]
        with self.assertRaises(RuntimeError):
            self.validate()

    def test_negative_counter(self):
        self.recovery["stages"]["summarisation"]["saved"] = -1
        with self.assertRaises(RuntimeError):
            self.validate()

    def test_boolean_counter(self):
        self.recovery["stages"]["topic_grouping"]["saved"] = True
        with self.assertRaises(RuntimeError):
            self.validate()

    def test_unsaved_operation(self):
        self.recovery["stages"]["classification"]["saved"] = 11
        with self.assertRaises(RuntimeError):
            self.validate()

    def test_inconsistent_totals(self):
        self.recovery["total_executed"] = 18
        with self.assertRaises(RuntimeError):
            self.validate()

    def test_inconsistent_stage_counts(self):
        self.recovery["stages"]["summarisation"]["recovered"] = 1
        with self.assertRaises(RuntimeError):
            self.validate()

    def test_inconsistent_logical_operations(self):
        self.metadata["classification_operations"] = 11
        with self.assertRaises(RuntimeError):
            self.validate()

    def test_exceeded_operation_budget(self):
        with self.assertRaises(RuntimeError):
            self.validate(maximum=18)

    def test_inconsistent_classification_execution(self):
        self.retry["operations_started"] = 11
        with self.assertRaises(RuntimeError):
            self.validate()

    def test_inconsistent_retry_count(self):
        self.retry["retry_count"] = 1
        with self.assertRaises(RuntimeError):
            self.validate()

    def test_failed_classification(self):
        self.retry["failed_operations"] = 1
        with self.assertRaises(RuntimeError):
            self.validate()

    def test_unexpected_provider_count(self):
        self.retry["actual_provider_requests"] = 19
        with self.assertRaises(RuntimeError):
            self.validate()


if __name__ == "__main__":
    unittest.main()
