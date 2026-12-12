"""Process-wide concurrency protection for AI workflows."""

from contextlib import contextmanager
from threading import Lock

from fastapi import HTTPException


_GENERATION_LOCK = Lock()


def is_ai_processing_active() -> bool:
    """Return an observational snapshot of processing state."""
    return _GENERATION_LOCK.locked()


@contextmanager
def exclusive_ai_processing():
    """Acquire exclusive AI processing access without queuing."""

    acquired = _GENERATION_LOCK.acquire(
        blocking=False,
    )

    if not acquired:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "ai_processing_busy",
                "message": (
                    "Another AI processing operation is "
                    "already running. Please try again "
                    "after it finishes."
                ),
            },
        )

    try:
        yield

    finally:
        _GENERATION_LOCK.release()
