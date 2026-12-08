
from collections import Counter
from dataclasses import dataclass, field


TELEMETRY_VERSION = "1.0.0"


@dataclass
class RetryTelemetry:
    """
    Execution-specific telemetry for instrumented
    AI operations.

    No global state, external requests or
    sensitive lecture content is stored.
    """

    operations_started: int = 0
    operation_attempts: int = 0

    successful_operations: int = 0
    recovered_operations: int = 0
    failed_operations: int = 0

    retry_count: int = 0
    retry_wait_seconds: float = 0.0

    provider_status_counts: Counter = field(
        default_factory=Counter
    )

    failure_reason_counts: Counter = field(
        default_factory=Counter
    )

    def record_operation_started(self):
        self.operations_started += 1

    def record_attempt(self, attempt):
        self.operation_attempts += 1

        if attempt > 1:
            self.retry_count += 1

    def record_provider_error(self, status_code):
        if status_code is not None:
            self.provider_status_counts[
                str(status_code)
            ] += 1

    def record_retry_wait(self, seconds):
        self.retry_wait_seconds += seconds

    def record_success(self, attempt):
        self.successful_operations += 1

        if attempt > 1:
            self.recovered_operations += 1

    def record_failure(self, reason):
        self.failed_operations += 1

        self.failure_reason_counts[
            reason
        ] += 1

    def snapshot(self):
        """
        Return an independent, JSON-serialisable
        snapshot of the current telemetry.
        """

        completed_operations = (
            self.successful_operations
            + self.failed_operations
        )

        incomplete_operations = (
            self.operations_started
            - completed_operations
        )

        immediate_successes = (
            self.successful_operations
            - self.recovered_operations
        )

        return {
            "telemetry_version": TELEMETRY_VERSION,

            "scope": "concept_classification",

            "operations_started": (
                self.operations_started
            ),

            "operation_attempts": (
                self.operation_attempts
            ),

            "retry_count": self.retry_count,

            "successful_operations": (
                self.successful_operations
            ),

            "immediate_successes": (
                immediate_successes
            ),

            "recovered_operations": (
                self.recovered_operations
            ),

            "failed_operations": (
                self.failed_operations
            ),

            "incomplete_operations": (
                incomplete_operations
            ),

            "retry_wait_seconds": round(
                self.retry_wait_seconds,
                4,
            ),

            "provider_status_counts": dict(
                sorted(
                    self.provider_status_counts.items()
                )
            ),

            "failure_reason_counts": dict(
                sorted(
                    self.failure_reason_counts.items()
                )
            ),

            "actual_provider_requests": None,

            "provider_request_counting_enabled": False,
        }
