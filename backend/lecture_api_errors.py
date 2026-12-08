
from fastapi import HTTPException

from google.genai.errors import (
    ClientError,
    ServerError,
)

from lecture_summariser import (
    AIServiceUnavailableError,
)

from lecture_pipeline import (
    LecturePipelineError,
)

from lecture_processing_limits import (
    LectureLimitExceededError,
)


TEMPORARY_PROVIDER_STATUS_CODES = {
    429,
    500,
    502,
    503,
    504,
}

AI_PROCESSING_STAGES = {
    "chunk_summarisation",
    "concept_classification",
    "topic_grouping",
}


def get_exception_chain(error):
    """
    Inspect nested exceptions without exposing
    their internal messages to API consumers.
    """

    chain = []
    visited = set()

    current = error

    while current is not None:

        if id(current) in visited:
            break

        visited.add(id(current))
        chain.append(current)

        current = (
            current.__cause__
            or current.__context__
        )

    return chain


def is_temporary_ai_failure(error):
    for cause in get_exception_chain(error):

        if isinstance(
            cause,
            AIServiceUnavailableError,
        ):
            return True

        if isinstance(
            cause,
            (ClientError, ServerError),
        ):
            code = getattr(cause, "code", None)

            try:
                code = int(code)

            except (TypeError, ValueError):
                continue

            if code in TEMPORARY_PROVIDER_STATUS_CODES:
                return True

    return False


def translate_study_guide_error(error):
    """
    Convert application errors into safe,
    consistent HTTP responses.
    """

    if isinstance(error, HTTPException):
        return error

    if isinstance(
        error,
        LectureLimitExceededError,
    ):
        return HTTPException(
            status_code=413,
            detail={
                "code": "lecture_limit_exceeded",
                "message": (
                    "Transcript exceeds processing limits."
                ),
                "limit": error.limit,
                "observed": error.observed,
                "maximum": error.maximum,
            },
        )

    if is_temporary_ai_failure(error):
        return HTTPException(
            status_code=503,
            detail={
                "code": "ai_service_unavailable",
                "message": (
                    "AI service temporarily unavailable. "
                    "Please try again later."
                ),
            },
            headers={
                "Retry-After": "60",
            },
        )

    if isinstance(error, LecturePipelineError):

        stage = error.stage

        if stage == "input_validation":
            return HTTPException(
                status_code=422,
                detail={
                    "code": "invalid_lecture_input",
                    "message": (
                        "Lecture input is invalid."
                    ),
                    "stage": stage,
                },
            )

        if stage == "model_configuration":
            return HTTPException(
                status_code=500,
                detail={
                    "code": "model_configuration_error",
                    "message": (
                        "AI service configuration failed."
                    ),
                    "stage": stage,
                },
            )

        if stage in AI_PROCESSING_STAGES:
            return HTTPException(
                status_code=502,
                detail={
                    "code": "ai_processing_failed",
                    "message": (
                        "AI lecture processing failed."
                    ),
                    "stage": stage,
                },
            )

        return HTTPException(
            status_code=500,
            detail={
                "code": "lecture_pipeline_failed",
                "message": (
                    "Internal lecture processing failed."
                ),
                "stage": stage,
            },
        )

    if isinstance(error, ValueError):
        return HTTPException(
            status_code=422,
            detail={
                "code": "invalid_transcript",
                "message": (
                    "Transcript validation failed."
                ),
            },
        )

    return HTTPException(
        status_code=500,
        detail={
            "code": "internal_error",
            "message": (
                "An unexpected processing error occurred."
            ),
        },
    )
