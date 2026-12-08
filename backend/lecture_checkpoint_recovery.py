"""Validated recovery of completed lecture AI operations."""

import hashlib
from pathlib import Path
from threading import Lock

from lecture_checkpoint_store import CheckpointStore
from lecture_topic_grouper import (
    build_concept_index,
    reconstruct_topic_sections,
)
from lecture_topic_grouper_production import (
    validate_concept_integrity,
)


ROOT = Path(__file__).resolve().parent

CHECKPOINT_ROOT = ROOT / "data" / "lecture_checkpoints"

IMPLEMENTATION_FILES = (
    "lecture_summariser.py",
    "schemas.py",
    "evaluation/concept_depth.py",
    "evaluation/timestamp_validator.py",
    "lecture_chunker.py",
    "lecture_merger.py",
    "lecture_merger_experimental.py",
    "lecture_organiser.py",
    "lecture_topic_grouper.py",
    "lecture_topic_grouper_experimental.py",
    "lecture_topic_grouper_production.py",
    "lecture_pipeline.py",
    "lecture_checkpoint_store.py",
    "lecture_checkpoint_recovery.py",
)

STAGES = (
    "summarisation",
    "classification",
    "topic_grouping",
)

# Serialise checkpoint operations within this process.
_OPERATION_LOCK = Lock()


def implementation_fingerprints():
    return {
        filename: hashlib.sha256(
            (ROOT / filename).read_bytes()
        ).hexdigest()
        for filename in IMPLEMENTATION_FILES
    }


def validate_grouping_checkpoint(
    result,
    organised_summary,
    model,
    configuration,
):
    if not isinstance(result, dict):
        raise ValueError("Invalid grouping checkpoint.")

    concept_index = build_concept_index(
        organised_summary
    )

    integrity = validate_concept_integrity(
        result,
        concept_index,
    )

    raw_grouping = {
        "sections": [
            {
                "title": section["title"],
                "concept_ids": [
                    concept["concept_id"]
                    for concept in section["concepts"]
                ],
            }
            for section in result["sections"]
        ]
    }

    expected = reconstruct_topic_sections(
        raw_grouping,
        concept_index,
    )

    expected.update({
        "configuration": configuration,
        "model": model,
        "chunk_count": organised_summary.get(
            "chunk_count"
        ),
        "production_metadata": {
            "requested_configuration": configuration,
            "effective_configuration": configuration,
            "model": model,
            "automatic_fallback_enabled": False,
            "fallback_used": False,
            "concept_integrity": integrity,
        },
    })

    if result != expected:
        raise ValueError(
            "Grouping checkpoint reconstruction mismatch."
        )

    return True


class CheckpointRecovery:

    def __init__(
        self,
        *,
        segments,
        model,
        configuration,
        chunk_minutes,
        merge_window_seconds,
        root=CHECKPOINT_ROOT,
    ):
        identity = {
            "recovery_version": 1,
            "segments": segments,
            "model": model,
            "configuration": configuration,
            "chunk_minutes": chunk_minutes,
            "merge_window_seconds": merge_window_seconds,
            "implementation": implementation_fingerprints(),
        }

        self.store = CheckpointStore(
            root=root,
            identity=identity,
        )

        self.counts = {
            stage: {
                "recovered": 0,
                "executed": 0,
                "saved": 0,
            }
            for stage in STAGES
        }

    def execute(
        self,
        stage,
        inputs,
        *,
        operation,
        validate,
    ):
        if stage not in STAGES:
            raise ValueError(
                "Unsupported recovery stage."
            )

        with _OPERATION_LOCK:

            recovered = self.store.load(
                stage,
                inputs,
                validate=validate,
            )

            if recovered is not None:
                self.counts[stage]["recovered"] += 1

                print(
                    f"Recovered checkpoint: {stage}",
                    flush=True,
                )

                return recovered

            self.counts[stage]["executed"] += 1

            result = operation()

            self.store.save(
                stage,
                inputs,
                result,
                validate=validate,
            )

            self.counts[stage]["saved"] += 1

            print(
                f"Saved checkpoint: {stage}",
                flush=True,
            )

            return result

    def snapshot(self):
        return {
            "checkpoint_version": 1,
            "enabled": True,
            "execution_fingerprint": (
                self.store.identity_hash
            ),
            "stages": {
                stage: dict(counts)
                for stage, counts in self.counts.items()
            },
            "total_recovered": sum(
                counts["recovered"]
                for counts in self.counts.values()
            ),
            "total_executed": sum(
                counts["executed"]
                for counts in self.counts.values()
            ),
            "total_saved": sum(
                counts["saved"]
                for counts in self.counts.values()
            ),
        }
