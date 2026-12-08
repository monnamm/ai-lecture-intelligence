
import os
import re
import logging
import json

from ai_telemetry import RetryTelemetry

from copy import deepcopy
from time import perf_counter

from dotenv import load_dotenv
from google import genai

from lecture_chunker import chunk_transcript
from ai_resilience import execute_with_retry

from lecture_summariser import summarise_lecture

from lecture_merger_experimental import (
    MERGER_VERSION,
    merge_chunk_summaries_conservative as merge_chunk_summaries,
)

from lecture_organiser import organise_concepts

from lecture_topic_grouper_production import (
    group_lecture_topics,
    resolve_production_configuration,
)

from evaluation.timestamp_validator import (
    validate_summary_timestamps
    as validate_source_timestamps,
)

from schemas import LectureSummary

from lecture_checkpoint_recovery import (
    CheckpointRecovery,
    validate_grouping_checkpoint,
)


def validate_summary_checkpoint(result, chunk):
    summary = LectureSummary.model_validate(
        result
    ).model_dump()

    validation = validate_source_timestamps(
        summary,
        chunk["segments"],
    )

    return (
        summary == result
        and validation["all_valid"] is True
    )


def validate_classification_checkpoint(
    result, concept, timestamps
):
    validate_classification(
        result, concept, timestamps
    )
    return True


logger = logging.getLogger(__name__)

DEFAULT_CHUNK_MINUTES = 5
DEFAULT_MERGE_WINDOW_SECONDS = 300
DEFAULT_MODEL = "gemini-3.5-flash-lite"

PIPELINE_VERSION = "1.1.0"

TIMESTAMP_PATTERN = re.compile(
    r"^\d{1,2}:\d{2}(?::\d{2})?$"
)

CLASSIFICATIONS = {
    "explained",
    "mentioned",
    "uncertain",
}


class LecturePipelineError(RuntimeError):
    """Failure during lecture pipeline processing."""

    def __init__(self, stage, message):
        self.stage = stage
        super().__init__(f"{stage}: {message}")


def normalise_segment_timestamp(timestamp):
    if not isinstance(timestamp, str):
        raise ValueError(
            "Timestamp must be a string."
        )

    if not TIMESTAMP_PATTERN.fullmatch(timestamp):
        raise ValueError(
            f"Invalid timestamp: {timestamp!r}"
        )

    parts = [
        int(part)
        for part in timestamp.split(":")
    ]

    if len(parts) == 2:
        minutes, seconds = parts
        hours = 0

    else:
        hours, minutes, seconds = parts

        if minutes >= 60:
            raise ValueError(
                f"Invalid minutes: {timestamp}"
            )

    if seconds >= 60:
        raise ValueError(
            f"Invalid seconds: {timestamp}"
        )

    total_seconds = (
        hours * 3600
        + minutes * 60
        + seconds
    )

    hours, remainder = divmod(
        total_seconds,
        3600,
    )

    minutes, seconds = divmod(
        remainder,
        60,
    )

    if hours > 99:
        raise ValueError(
            "Timestamp exceeds supported range."
        )

    normalised = (
        f"{hours:02d}:"
        f"{minutes:02d}:"
        f"{seconds:02d}"
    )

    return normalised, total_seconds


def prepare_transcript_segments(segments):
    if not isinstance(segments, list):
        raise ValueError(
            "Transcript segments must be a list."
        )

    if not segments:
        raise ValueError(
            "Transcript contains no segments."
        )

    prepared = []

    for position, segment in enumerate(
        segments,
        start=1,
    ):
        if not isinstance(segment, dict):
            raise ValueError(
                f"Invalid segment at position {position}."
            )

        timestamp, start_seconds = (
            normalise_segment_timestamp(
                segment.get("timestamp")
            )
        )

        text = segment.get("text")

        if not isinstance(text, str):
            raise ValueError(
                f"Invalid text at position {position}."
            )

        if not text.strip():
            continue

        if "\n" in text or "\r" in text:
            raise ValueError(
                f"Multiline segment at position {position}."
            )

        if "start_seconds" in segment:
            supplied_seconds = segment["start_seconds"]

            if (
                type(supplied_seconds) is not int
                or supplied_seconds != start_seconds
            ):
                raise ValueError(
                    f"Timestamp mismatch at "
                    f"position {position}."
                )

        prepared.append({
            "timestamp": timestamp,
            "start_seconds": start_seconds,
            "text": text.strip(),
        })

    if not prepared:
        raise ValueError(
            "Transcript contains no usable text."
        )

    prepared.sort(
        key=lambda segment: segment["start_seconds"]
    )

    return prepared


def validate_pipeline_configuration(
    chunk_minutes,
    merge_window_seconds,
    configuration,
):
    if (
        type(chunk_minutes) is not int
        or chunk_minutes <= 0
    ):
        raise ValueError(
            "chunk_minutes must be a positive integer."
        )

    if (
        type(merge_window_seconds) is not int
        or merge_window_seconds < 0
    ):
        raise ValueError(
            "merge_window_seconds must be "
            "a non-negative integer."
        )

    return resolve_production_configuration(
        configuration
    )


def resolve_pipeline_model():
    load_dotenv()

    model = os.getenv("GEMINI_MODEL")

    if not model or not model.strip():
        raise ValueError(
            "GEMINI_MODEL must be explicitly configured "
            "to ensure consistent model selection."
        )

    if model != model.strip():
        raise ValueError(
            "GEMINI_MODEL contains surrounding whitespace."
        )

    return model


def create_pipeline_client():
    load_dotenv()

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key or not api_key.strip():
        raise ValueError(
            "GEMINI_API_KEY is not configured."
        )

    return genai.Client(
        api_key=api_key
    )




def classify_concept_for_pipeline(
    concept,
    transcript,
    expected_model,
    *,
    telemetry=None,
):
    """
    Classify one concept using bounded production
    retries and execution-specific telemetry.
    """

    from evaluation import concept_depth

    if concept_depth.MODEL != expected_model:
        raise ValueError(
            "Classifier model does not match "
            "the pipeline model."
        )

    def classification_operation():
        return concept_depth.classify_concept_depth(
            concept,
            transcript,
            max_retries=1,
        )

    return execute_with_retry(
        classification_operation,
        operation_name="concept_classification",
        telemetry=telemetry,
    )



def validate_classification(
    classification,
    concept,
    source_timestamps,
):
    if not isinstance(classification, dict):
        raise ValueError(
            "Invalid classification response."
        )

    if classification.get("concept") != concept["concept"]:
        raise ValueError(
            "Classification concept mismatch."
        )

    if (
        classification.get("timestamp")
        != concept["timestamp"]
    ):
        raise ValueError(
            "Classification timestamp mismatch."
        )

    if (
        classification.get("classification")
        not in CLASSIFICATIONS
    ):
        raise ValueError(
            "Unsupported concept classification."
        )

    reasoning = classification.get("reasoning")

    if not isinstance(reasoning, str):
        raise ValueError(
            "Classification reasoning must be a string."
        )

    evidence = classification.get(
        "evidence_timestamp"
    )

    if evidence is not None:
        if (
            not isinstance(evidence, str)
            or evidence not in source_timestamps
        ):
            raise ValueError(
                "Classification evidence timestamp "
                "does not exist in the transcript."
            )

    return classification


def process_lecture(
    segments,
    *,
    chunk_minutes=DEFAULT_CHUNK_MINUTES,
    merge_window_seconds=DEFAULT_MERGE_WINDOW_SECONDS,
    configuration=None,
):
    """
    Process timestamped lecture segments into a
    structured, semantically organised study guide.

    This function does not write evaluation files,
    reuse evaluation caches or perform automatic
    cross-configuration fallback.
    """

    pipeline_started = perf_counter()

    retry_telemetry = RetryTelemetry()
    recovery = None

    def run_operation(
        stage_name, inputs, operation, validate
    ):
        if recovery is None:
            return operation()

        return recovery.execute(
            stage_name,
            inputs,
            operation=operation,
            validate=validate,
        )

    stage_timings = {}
    stage = "input_validation"

    try:
        stage_started = perf_counter()

        selected_configuration = (
            validate_pipeline_configuration(
                chunk_minutes,
                merge_window_seconds,
                configuration,
            )
        )

        prepared_segments = (
            prepare_transcript_segments(segments)
        )

        source_timestamps = {
            segment["timestamp"]
            for segment in prepared_segments
        }

        stage_timings[stage] = round(
            perf_counter() - stage_started,
            4,
        )

        # -----------------------------------------
        # Stage 2: Model and client configuration
        # -----------------------------------------

        stage = "model_configuration"
        stage_started = perf_counter()

        model = resolve_pipeline_model()

        client = create_pipeline_client()

        if os.getenv(
            "LECTURE_CHECKPOINTS_ENABLED", "0"
        ) == "1":
            recovery = CheckpointRecovery(
                segments=prepared_segments,
                model=model,
                configuration=selected_configuration,
                chunk_minutes=chunk_minutes,
                merge_window_seconds=merge_window_seconds,
            )

        stage_timings[stage] = round(
            perf_counter() - stage_started,
            4,
        )

        # -----------------------------------------
        # Stage 3: Lecture chunking
        # -----------------------------------------

        stage = "chunking"
        stage_started = perf_counter()

        chunks = chunk_transcript(
            prepared_segments,
            chunk_minutes=chunk_minutes,
        )

        if not chunks:
            raise ValueError(
                "Chunker returned no chunks."
            )

        if sum(
            chunk["segment_count"]
            for chunk in chunks
        ) != len(prepared_segments):
            raise ValueError(
                "Chunk segment counts do not reconcile."
            )

        chunks_by_id = {
            chunk["chunk_id"]: chunk
            for chunk in chunks
        }

        if len(chunks_by_id) != len(chunks):
            raise ValueError(
                "Duplicate chunk identifiers."
            )

        stage_timings[stage] = round(
            perf_counter() - stage_started,
            4,
        )

        print(
            f"Prepared {len(prepared_segments)} segments "
            f"across {len(chunks)} chunks.",
            flush=True,
        )

        # -----------------------------------------
        # Stage 4: Chunk summarisation
        # -----------------------------------------

        stage = "chunk_summarisation"
        stage_started = perf_counter()

        chunk_summaries = []

        for chunk in chunks:
            chunk_id = chunk["chunk_id"]

            print(
                f"Summarising chunk "
                f"{chunk_id}/{len(chunks)}...",
                flush=True,
            )

            if os.getenv("GEMINI_MODEL") != model:
                raise ValueError(
                    "Model configuration changed "
                    "during processing."
                )

            summary_started = perf_counter()

            raw_summary = run_operation(
                "summarisation",
                {"chunk": chunk},
                lambda: summarise_lecture(chunk["text"]),
                lambda result: validate_summary_checkpoint(
                    result, chunk
                ),
            )

            summary = LectureSummary.model_validate(
                raw_summary
            ).model_dump()

            timestamp_validation = (
                validate_source_timestamps(
                    summary,
                    chunk["segments"],
                )
            )

            if not timestamp_validation["all_valid"]:
                raise ValueError(
                    f"Invalid source timestamp in "
                    f"chunk {chunk_id}."
                )

            chunk_summaries.append({
                "chunk_id": chunk_id,
                "start_timestamp": (
                    chunk["start_timestamp"]
                ),
                "end_timestamp": (
                    chunk["end_timestamp"]
                ),
                "segment_count": (
                    chunk["segment_count"]
                ),
                "lecture_summary": (
                    summary["lecture_summary"]
                ),
                "key_concepts": (
                    summary["key_concepts"]
                ),
                "timestamp_validation": (
                    timestamp_validation
                ),
                "processing_time_seconds": round(
                    perf_counter() - summary_started,
                    4,
                ),
            })

        stage_timings[stage] = round(
            perf_counter() - stage_started,
            4,
        )

        extracted_concept_count = sum(
            len(chunk["key_concepts"])
            for chunk in chunk_summaries
        )

        # -----------------------------------------
        # Stage 5: Concept merging
        # -----------------------------------------

        stage = "concept_merging"
        stage_started = perf_counter()

        merged_summary = merge_chunk_summaries(
            chunk_summaries,
            merge_window_seconds=merge_window_seconds,
        )

        merged_concepts = (
            merged_summary["key_concepts"]
        )

        if (
            merged_summary["concept_count"]
            != len(merged_concepts)
        ):
            raise ValueError(
                "Merged concept count mismatch."
            )

        if (
            merged_summary["chunk_count"]
            != len(chunks)
        ):
            raise ValueError(
                "Merged chunk count mismatch."
            )

        if len(merged_concepts) > extracted_concept_count:
            raise ValueError(
                "Merger returned additional concepts."
            )

        for concept in merged_concepts:
            source_chunk = chunks_by_id.get(
                concept["source_chunk"]
            )

            if source_chunk is None:
                raise ValueError(
                    "Unknown source chunk."
                )

            chunk_timestamps = {
                segment["timestamp"]
                for segment in source_chunk["segments"]
            }

            if (
                concept["timestamp"]
                not in chunk_timestamps
            ):
                raise ValueError(
                    "Merged concept has an invalid "
                    "source timestamp."
                )

        stage_timings[stage] = round(
            perf_counter() - stage_started,
            4,
        )

        print(
            f"Merged {extracted_concept_count} extracted "
            f"concepts into {len(merged_concepts)} concepts.",
            flush=True,
        )

        # -----------------------------------------
        # Stage 6: Concept depth classification
        # -----------------------------------------

        stage = "concept_classification"
        stage_started = perf_counter()

        classifications = []

        for position, concept in enumerate(
            merged_concepts,
            start=1,
        ):
            source_chunk = chunks_by_id[
                concept["source_chunk"]
            ]

            print(
                f"Classifying concept "
                f"{position}/{len(merged_concepts)}...",
                flush=True,
            )

            chunk_timestamps = {
                segment["timestamp"]
                for segment in source_chunk["segments"]
            }

            classification = run_operation(
                "classification",
                {
                    "concept": concept,
                    "source_text": source_chunk["text"],
                },
                lambda: classify_concept_for_pipeline(
                    concept,
                    source_chunk["text"],
                    expected_model=model,
                    telemetry=retry_telemetry,
                ),
                lambda result: (
                    validate_classification_checkpoint(
                        result, concept, chunk_timestamps
                    )
                ),
            )

            classifications.append(
                validate_classification(
                    classification,
                    concept,
                    chunk_timestamps,
                )
            )

        stage_timings[stage] = round(
            perf_counter() - stage_started,
            4,
        )

        # -----------------------------------------
        # Stage 7: Concept organisation
        # -----------------------------------------

        stage = "concept_organisation"
        stage_started = perf_counter()

        organised_summary = organise_concepts(
            merged_summary,
            classifications,
        )

        classification_counts = {
            "explained": len(
                organised_summary["explained_concepts"]
            ),
            "mentioned": len(
                organised_summary["mentioned_concepts"]
            ),
            "uncertain": len(
                organised_summary["uncertain_concepts"]
            ),
        }

        if (
            sum(classification_counts.values())
            != len(merged_concepts)
        ):
            raise ValueError(
                "Organised concept counts do not reconcile."
            )

        if (
            organised_summary["total_concepts"]
            != len(merged_concepts)
        ):
            raise ValueError(
                "Organised total concept count mismatch."
            )

        stage_timings[stage] = round(
            perf_counter() - stage_started,
            4,
        )

        # -----------------------------------------
        # Stage 8: Production topic grouping
        # -----------------------------------------

        stage = "topic_grouping"
        stage_started = perf_counter()

        grouped_summary = run_operation(
            "topic_grouping",
            organised_summary,
            lambda: group_lecture_topics(
                organised_summary=organised_summary,
                client=client,
                model=model,
                configuration=selected_configuration,
            ),
            lambda result: validate_grouping_checkpoint(
                result,
                organised_summary,
                model,
                selected_configuration,
            ),
        )

        if (
            grouped_summary["total_concepts"]
            != len(merged_concepts)
        ):
            raise ValueError(
                "Grouped concept count mismatch."
            )

        stage_timings[stage] = round(
            perf_counter() - stage_started,
            4,
        )

        # -----------------------------------------
        # Stage 9: Final output validation
        # -----------------------------------------

        stage = "final_validation"
        stage_started = perf_counter()

        validated_concepts = 0
        missing_evidence_count = 0

        for section in grouped_summary["sections"]:
            for concept in section["concepts"]:
                if (
                    concept["timestamp"]
                    not in source_timestamps
                ):
                    raise ValueError(
                        "Final concept timestamp "
                        "is not in the source transcript."
                    )

                evidence = concept.get(
                    "evidence_timestamp"
                )

                if evidence is None:
                    missing_evidence_count += 1

                elif evidence not in source_timestamps:
                    raise ValueError(
                        "Final evidence timestamp "
                        "is not in the source transcript."
                    )

                validated_concepts += 1

        if validated_concepts != len(merged_concepts):
            raise ValueError(
                "Final concept count mismatch."
            )

        stage_timings[stage] = round(
            perf_counter() - stage_started,
            4,
        )

        production_metadata = grouped_summary[
            "production_metadata"
        ]

        result = {
            "pipeline_version": PIPELINE_VERSION,
            "status": "success",
            "model": model,
            "configuration": (
                selected_configuration
            ),
            "transcript": {
                "segment_count": len(
                    prepared_segments
                ),
                "first_timestamp": (
                    prepared_segments[0]["timestamp"]
                ),
                "last_timestamp": (
                    prepared_segments[-1]["timestamp"]
                ),
            },
            "chunk_count": len(chunks),
            "chunk_summaries": chunk_summaries,
            "total_concepts": len(merged_concepts),
            "classification_counts": (
                classification_counts
            ),
            "section_count": (
                grouped_summary["section_count"]
            ),
            "sections": (
                grouped_summary["sections"]
            ),
            "validation": {
                "all_concept_timestamps_valid": True,
                "all_non_null_evidence_timestamps_valid": True,
                "validated_concepts": validated_concepts,
                "missing_evidence_count": (
                    missing_evidence_count
                ),
                "concept_integrity": deepcopy(
                    production_metadata[
                        "concept_integrity"
                    ]
                ),
            },
            "processing_metadata": {
                "merger_version": MERGER_VERSION,
                "merger_method": "conservative",
                "chunk_minutes": chunk_minutes,
                "retry_telemetry": retry_telemetry.snapshot(),
                "merge_window_seconds": (
                    merge_window_seconds
                ),
                "extracted_concept_count": (
                    extracted_concept_count
                ),
                "merged_concept_count": (
                    len(merged_concepts)
                ),
                "removed_duplicate_count": (
                    extracted_concept_count
                    - len(merged_concepts)
                ),
                "classification_operations": (
                    len(classifications)
                ),
                "summarisation_operations": (
                    len(chunk_summaries)
                ),
                "topic_grouping_operations": (
                    1 if merged_concepts else 0
                ),
                "cache_enabled": recovery is not None,
                "checkpoint_recovery": (
                    recovery.snapshot()
                    if recovery is not None
                    else {"enabled": False}
                ),
                "stage_timings_seconds": (
                    stage_timings
                ),
                "total_processing_time_seconds": round(
                    perf_counter() - pipeline_started,
                    4,
                ),
                "topic_grouping": (
                    production_metadata
                ),
            },
        }

        print(
            "Lecture pipeline completed successfully.",
            flush=True,
        )

        return result

    except Exception as error:
        logger.error('Lecture pipeline failure telemetry: stage=%s error_type=%s retry_telemetry=%s checkpoint_recovery=%s', stage, type(error).__name__, json.dumps(retry_telemetry.snapshot(), sort_keys=True), json.dumps(recovery.snapshot() if recovery is not None else {'enabled': False}, sort_keys=True))
        raise LecturePipelineError(
            stage=stage,
            message=(
                f"Processing failed "
                f"({type(error).__name__})."
            ),
        ) from error
