
from lecture_pipeline import (
    prepare_transcript_segments,
)

from lecture_chunker import chunk_transcript


MAX_LECTURE_MINUTES = 120
MAX_TRANSCRIPT_SEGMENTS = 2000
MAX_TRANSCRIPT_CHARACTERS = 200_000

CHUNK_MINUTES = 5
MAX_CHUNKS = 24

MAX_CONCEPTS_PER_CHUNK = 3
MAX_LOGICAL_AI_OPERATIONS = 100


class LectureLimitExceededError(ValueError):
    """Lecture exceeds configured processing limits."""

    def __init__(self, limit, observed, maximum):
        self.limit = limit
        self.observed = observed
        self.maximum = maximum

        super().__init__(
            f"{limit} exceeded: "
            f"{observed} > {maximum}"
        )


def enforce_limit(name, observed, maximum):
    if observed > maximum:
        raise LectureLimitExceededError(
            limit=name,
            observed=observed,
            maximum=maximum,
        )


def estimate_logical_operations(chunk_count):
    if (
        type(chunk_count) is not int
        or chunk_count < 0
    ):
        raise ValueError(
            "chunk_count must be a non-negative integer."
        )

    summarisation_operations = chunk_count

    maximum_classification_operations = (
        chunk_count * MAX_CONCEPTS_PER_CHUNK
    )

    topic_grouping_operations = (
        1 if chunk_count else 0
    )

    return {
        "summarisation_operations": (
            summarisation_operations
        ),
        "maximum_classification_operations": (
            maximum_classification_operations
        ),
        "topic_grouping_operations": (
            topic_grouping_operations
        ),
        "maximum_logical_ai_operations": (
            summarisation_operations
            + maximum_classification_operations
            + topic_grouping_operations
        ),
    }


def validate_lecture_processing_limits(
    transcript_record,
):
    if not isinstance(transcript_record, dict):
        raise ValueError(
            "Transcript record must be a dictionary."
        )

    segments = transcript_record.get("segments")

    if not isinstance(segments, list):
        raise ValueError(
            "Transcript segments must be a list."
        )

    # Reject oversized input before further processing.

    enforce_limit(
        "transcript_segments",
        len(segments),
        MAX_TRANSCRIPT_SEGMENTS,
    )

    original_transcript = transcript_record.get(
        "original_transcript"
    )

    if not isinstance(original_transcript, str):
        raise ValueError(
            "Original transcript must be a string."
        )

    original_character_count = len(
        original_transcript
    )

    enforce_limit(
        "transcript_characters",
        original_character_count,
        MAX_TRANSCRIPT_CHARACTERS,
    )

    segment_character_count = 0

    for segment in segments:
        if not isinstance(segment, dict):
            raise ValueError(
                "Invalid transcript segment."
            )

        text = segment.get("text")

        if not isinstance(text, str):
            raise ValueError(
                "Invalid transcript segment text."
            )

        segment_character_count += len(text)

        enforce_limit(
            "segment_characters",
            segment_character_count,
            MAX_TRANSCRIPT_CHARACTERS,
        )

    # Reuse production transcript validation.

    prepared_segments = (
        prepare_transcript_segments(segments)
    )

    first_timestamp = prepared_segments[0][
        "start_seconds"
    ]

    last_timestamp = prepared_segments[-1][
        "start_seconds"
    ]

    maximum_timestamp_seconds = (
        MAX_LECTURE_MINUTES * 60
    )

    enforce_limit(
        "last_timestamp_seconds",
        last_timestamp,
        maximum_timestamp_seconds,
    )

    # Determine the actual number of chunks using
    # the existing production chunking implementation.

    chunks = chunk_transcript(
        prepared_segments,
        chunk_minutes=CHUNK_MINUTES,
    )

    chunk_count = len(chunks)

    enforce_limit(
        "lecture_chunks",
        chunk_count,
        MAX_CHUNKS,
    )

    estimated_operations = (
        estimate_logical_operations(chunk_count)
    )

    enforce_limit(
        "logical_ai_operations",
        estimated_operations[
            "maximum_logical_ai_operations"
        ],
        MAX_LOGICAL_AI_OPERATIONS,
    )

    return {
        "valid": True,
        "segment_count": len(prepared_segments),
        "original_segment_count": len(segments),
        "original_character_count": (
            original_character_count
        ),
        "segment_character_count": (
            segment_character_count
        ),
        "first_timestamp_seconds": first_timestamp,
        "last_timestamp_seconds": last_timestamp,
        "transcript_span_seconds": (
            last_timestamp - first_timestamp
        ),
        "chunk_minutes": CHUNK_MINUTES,
        "chunk_count": chunk_count,
        "estimated_operations": estimated_operations,
        "limits": {
            "maximum_lecture_minutes": (
                MAX_LECTURE_MINUTES
            ),
            "maximum_transcript_segments": (
                MAX_TRANSCRIPT_SEGMENTS
            ),
            "maximum_transcript_characters": (
                MAX_TRANSCRIPT_CHARACTERS
            ),
            "maximum_chunks": MAX_CHUNKS,
            "maximum_logical_ai_operations": (
                MAX_LOGICAL_AI_OPERATIONS
            ),
        },
    }
