
import logging
import math
import time

from dataclasses import dataclass
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Callable, TypeVar
from ai_telemetry import RetryTelemetry

from google.genai.errors import (
    ClientError,
    ServerError,
)


logger = logging.getLogger(__name__)

T = TypeVar("T")


RETRYABLE_PROVIDER_CODES = frozenset({
    429,
    500,
    502,
    503,
    504,
})


@dataclass(frozen=True)
class RetryPolicy:
    max_attempts: int = 3
    initial_delay_seconds: float = 2.0
    backoff_multiplier: float = 2.0
    maximum_delay_seconds: float = 60.0

    def __post_init__(self):
        if (
            type(self.max_attempts) is not int
            or not 1 <= self.max_attempts <= 5
        ):
            raise ValueError(
                "max_attempts must be between 1 and 5."
            )

        numeric_settings = {
            "initial_delay_seconds":
                self.initial_delay_seconds,
            "backoff_multiplier":
                self.backoff_multiplier,
            "maximum_delay_seconds":
                self.maximum_delay_seconds,
        }

        for name, value in numeric_settings.items():
            if (
                type(value) not in (int, float)
                or not math.isfinite(value)
            ):
                raise ValueError(
                    f"{name} must be a finite number."
                )

        if self.initial_delay_seconds <= 0:
            raise ValueError(
                "Initial delay must be positive."
            )

        if self.backoff_multiplier < 1:
            raise ValueError(
                "Backoff multiplier must be at least 1."
            )

        if (
            self.maximum_delay_seconds
            < self.initial_delay_seconds
        ):
            raise ValueError(
                "Maximum delay cannot be smaller "
                "than the initial delay."
            )


DEFAULT_RETRY_POLICY = RetryPolicy()


# ============================================================
# PROVIDER ERROR INSPECTION
# ============================================================

def get_provider_status_code(error):
    """
    Return the provider status code for a recognised
    Gemini API exception.

    Do not classify unrelated application exceptions
    as provider failures.
    """

    if not isinstance(
        error,
        (ClientError, ServerError),
    ):
        return None

    code = getattr(error, "code", None)

    try:
        return int(code)

    except (TypeError, ValueError, OverflowError):
        return None


def is_retryable_provider_error(error):
    """
    Only explicitly supported provider errors
    are eligible for automatic retries.
    """

    return (
        get_provider_status_code(error)
        in RETRYABLE_PROVIDER_CODES
    )


# ============================================================
# PROVIDER RETRY INSTRUCTIONS
# ============================================================

def get_retry_after_seconds(error):
    """
    Read Retry-After from the provider response,
    when the installed SDK exposes that response.

    Supports:
    - Numeric delay in seconds
    - HTTP date

    Returns None when unavailable or invalid.
    """

    response = getattr(error, "response", None)

    if response is None:
        return None

    headers = getattr(response, "headers", None)

    if headers is None:
        return None

    value = headers.get("Retry-After")

    if value is None:
        value = headers.get("retry-after")

    if value is None:
        return None

    try:
        seconds = float(value)

        if math.isfinite(seconds) and seconds >= 0:
            return seconds

        return None

    except (TypeError, ValueError):
        pass

    try:
        retry_date = parsedate_to_datetime(
            str(value)
        )

        if retry_date.tzinfo is None:
            retry_date = retry_date.replace(
                tzinfo=timezone.utc
            )

        now = datetime.now(timezone.utc)

        return max(
            0.0,
            (retry_date - now).total_seconds(),
        )

    except (
        TypeError,
        ValueError,
        OverflowError,
    ):
        return None


# ============================================================
# BACKOFF CALCULATION
# ============================================================

def calculate_retry_delay(
    failed_attempt,
    policy=DEFAULT_RETRY_POLICY,
    provider_retry_after=None,
):
    """
    Calculate a bounded exponential backoff delay.

    Return None if the provider requests a waiting
    period exceeding the permitted maximum.
    """

    if (
        type(failed_attempt) is not int
        or not 1 <= failed_attempt < policy.max_attempts
    ):
        raise ValueError(
            "Invalid failed attempt number."
        )

    delay = policy.initial_delay_seconds

    for _ in range(failed_attempt - 1):
        delay = min(
            delay * policy.backoff_multiplier,
            policy.maximum_delay_seconds,
        )

    if provider_retry_after is not None:
        if (
            type(provider_retry_after)
            not in (int, float)
            or not math.isfinite(provider_retry_after)
            or provider_retry_after < 0
        ):
            raise ValueError(
                "Invalid provider retry delay."
            )

        if (
            provider_retry_after
            > policy.maximum_delay_seconds
        ):
            return None

        delay = max(
            delay,
            provider_retry_after,
        )

    return min(
        delay,
        policy.maximum_delay_seconds,
    )


# ============================================================
# PRODUCTION RETRY EXECUTION
# ============================================================


def execute_with_retry(
    operation: Callable[[], T],
    *,
    operation_name: str,
    policy: RetryPolicy = DEFAULT_RETRY_POLICY,
    sleep_function: Callable[[float], None] = time.sleep,
    telemetry: RetryTelemetry | None = None,
) -> T:
    """
    Execute one AI operation with bounded retries
    and optional execution-specific telemetry.

    The operation must perform a single logical
    attempt and propagate provider exceptions.

    This function does not:
    - Retry the complete lecture pipeline
    - Switch AI models
    - Change prompts
    - Apply configuration fallback
    - Retry arbitrary application errors

    Original exceptions are preserved.
    """

    if not callable(operation):
        raise TypeError(
            "operation must be callable."
        )

    if (
        not isinstance(operation_name, str)
        or not operation_name.strip()
    ):
        raise ValueError(
            "operation_name must be non-empty."
        )

    if not isinstance(policy, RetryPolicy):
        raise TypeError(
            "policy must be a RetryPolicy."
        )

    if (
        telemetry is not None
        and not isinstance(telemetry, RetryTelemetry)
    ):
        raise TypeError(
            "telemetry must be a RetryTelemetry."
        )

    if telemetry is not None:
        telemetry.record_operation_started()

    for attempt in range(
        1,
        policy.max_attempts + 1,
    ):
        if telemetry is not None:
            telemetry.record_attempt(attempt)

        try:
            result = operation()

        except Exception as error:
            provider_code = (
                get_provider_status_code(error)
            )

            if telemetry is not None:
                telemetry.record_provider_error(
                    provider_code
                )

            if not is_retryable_provider_error(error):
                if telemetry is not None:
                    telemetry.record_failure(
                        "non_retryable_error"
                    )

                logger.warning(
                    "AI operation failed without retry: "
                    "operation=%s attempt=%d "
                    "error_type=%s provider_status=%s",
                    operation_name,
                    attempt,
                    type(error).__name__,
                    provider_code,
                )

                raise

            if attempt == policy.max_attempts:
                if telemetry is not None:
                    telemetry.record_failure(
                        "retry_attempts_exhausted"
                    )

                logger.error(
                    "AI retry attempts exhausted: "
                    "operation=%s attempts=%d "
                    "provider_status=%s",
                    operation_name,
                    attempt,
                    provider_code,
                )

                raise

            provider_retry_after = (
                get_retry_after_seconds(error)
            )

            delay = calculate_retry_delay(
                failed_attempt=attempt,
                policy=policy,
                provider_retry_after=provider_retry_after,
            )

            if delay is None:
                if telemetry is not None:
                    telemetry.record_failure(
                        "provider_delay_exceeds_limit"
                    )

                logger.warning(
                    "AI retry deferred: "
                    "operation=%s provider_status=%s "
                    "provider_retry_after=%s",
                    operation_name,
                    provider_code,
                    provider_retry_after,
                )

                raise

            logger.warning(
                "Retrying AI operation: "
                "operation=%s attempt=%d/%d "
                "provider_status=%s delay_seconds=%.2f",
                operation_name,
                attempt,
                policy.max_attempts,
                provider_code,
                delay,
            )

            sleep_function(delay)

            if telemetry is not None:
                telemetry.record_retry_wait(delay)

        else:
            if telemetry is not None:
                telemetry.record_success(attempt)

            if attempt > 1:
                logger.info(
                    "AI operation recovered: "
                    "operation=%s attempt=%d",
                    operation_name,
                    attempt,
                )

            return result

    raise RuntimeError(
        "Unexpected retry execution state."
    )
