
import json

from hashlib import sha256
from pathlib import Path

from dotenv import load_dotenv

from evaluation.panopto_loader import (
    load_panopto_transcript,
)

from lecture_pipeline import (
    prepare_transcript_segments,
    resolve_pipeline_model,
)

from lecture_topic_grouper_production import (
    resolve_production_configuration,
)

from lecture_processing_limits import (
    validate_lecture_processing_limits,
)


BACKEND_DIR = Path(__file__).resolve().parents[1]

SOURCE_PATH = (
    BACKEND_DIR
    / "data"
    / "real_lectures"
    / "automata_tutorial_12.txt"
)

OUTPUT_DIR = (
    BACKEND_DIR
    / "data"
    / "evaluation_results"
    / "live_lecture_validation"
)

TRANSCRIPT_PATH = (
    OUTPUT_DIR
    / "automata_tutorial_12_30min.txt"
)

MANIFEST_PATH = (
    OUTPUT_DIR
    / "preparation_manifest.json"
)

MAX_MINUTES = 30

EXPECTED_SEGMENTS = 229

EXPECTED_CHUNKS = 6

EXPECTED_MODEL = "gemini-3.5-flash-lite"

EXPECTED_CONFIGURATION = "v3_timestamp_hidden"


def hash_file(path):
    return sha256(path.read_bytes()).hexdigest()


def write_or_verify(path, content):
    """
    Create a new preparation artefact or verify
    an existing one without overwriting it.
    """

    if path.exists():

        if path.read_bytes() != content:
            raise RuntimeError(
                f"Existing artefact differs: {path.name}"
            )

        print(f"[VERIFIED] {path.name}")

        return

    with path.open("xb") as file:
        file.write(content)

    print(f"[CREATED] {path.name}")


def main():

    print("LIVE LECTURE VALIDATION PREPARATION")
    print("=" * 65)

    load_dotenv()

    if not SOURCE_PATH.is_file():
        raise FileNotFoundError(
            "Original Panopto transcript not found."
        )

    original_hash = hash_file(SOURCE_PATH)

    model = resolve_pipeline_model()

    configuration = (
        resolve_production_configuration()
    )

    if model != EXPECTED_MODEL:
        raise RuntimeError(
            f"Unexpected model: {model}"
        )

    if configuration != EXPECTED_CONFIGURATION:
        raise RuntimeError(
            f"Unexpected configuration: {configuration}"
        )

    print("[PASS] Original transcript available")
    print("[PASS] Expected Gemini model")
    print("[PASS] Expected production configuration")

    raw_segments = load_panopto_transcript(
        SOURCE_PATH,
        max_minutes=MAX_MINUTES,
    )

    segments = prepare_transcript_segments(
        raw_segments
    )

    if len(segments) != EXPECTED_SEGMENTS:
        raise RuntimeError(
            "Unexpected transcript segment count: "
            f"{len(segments)}"
        )

    if any(
        segment["start_seconds"] >= MAX_MINUTES * 60
        for segment in segments
    ):
        raise RuntimeError(
            "Segment exceeds the experiment time window."
        )

    print("[PASS] Expected transcript segment count")
    print("[PASS] All segments within 30-minute window")

    transcript_text = "\n".join(
        f"[{segment['timestamp']}] {segment['text']}"
        for segment in segments
    )

    transcript_text += "\n"

    transcript_bytes = transcript_text.encode("utf-8")

    record = {
        "lecture_title": (
            "Automata Theory Tutorial 12 - First 30 Minutes"
        ),
        "language": "he",
        "original_transcript": transcript_text,
        "segment_count": len(segments),
        "segments": segments,
    }

    processing_limits = (
        validate_lecture_processing_limits(record)
    )

    if processing_limits["chunk_count"] != EXPECTED_CHUNKS:
        raise RuntimeError(
            "Unexpected number of lecture chunks."
        )

    if not processing_limits["valid"]:
        raise RuntimeError(
            "Processing safeguards rejected the lecture."
        )

    print("[PASS] Production processing safeguards")
    print("[PASS] Expected chunk count")

    estimated_operations = processing_limits[
        "estimated_operations"
    ]

    if estimated_operations[
        "maximum_logical_ai_operations"
    ] != 25:
        raise RuntimeError(
            "Unexpected estimated AI workload."
        )

    print("[PASS] Expected logical AI workload")

    manifest = {
        "experiment_type": (
            "real_lecture_end_to_end_validation"
        ),
        "preparation_status": "success",
        "lecture_title": record["lecture_title"],
        "language": "he",
        "source_path": str(
            SOURCE_PATH.relative_to(BACKEND_DIR)
        ),
        "source_sha256": original_hash,
        "prepared_transcript_path": str(
            TRANSCRIPT_PATH.relative_to(BACKEND_DIR)
        ),
        "prepared_transcript_sha256": sha256(
            transcript_bytes
        ).hexdigest(),
        "maximum_minutes": MAX_MINUTES,
        "segment_count": len(segments),
        "first_timestamp": segments[0]["timestamp"],
        "last_timestamp": segments[-1]["timestamp"],
        "model": model,
        "configuration": configuration,
        "processing_limits": processing_limits,
        "live_execution_completed": False,
        "api_requests": 0,
    }

    manifest_bytes = (
        json.dumps(
            manifest,
            ensure_ascii=False,
            indent=2,
        ) + "\n"
    ).encode("utf-8")

    if hash_file(SOURCE_PATH) != original_hash:
        raise RuntimeError(
            "Original transcript changed during preparation."
        )

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Check existing artefacts before writing either.

    for path, content in (
        (TRANSCRIPT_PATH, transcript_bytes),
        (MANIFEST_PATH, manifest_bytes),
    ):
        if path.exists() and path.read_bytes() != content:
            raise RuntimeError(
                f"Existing artefact differs: {path.name}"
            )

    write_or_verify(
        TRANSCRIPT_PATH,
        transcript_bytes,
    )

    write_or_verify(
        MANIFEST_PATH,
        manifest_bytes,
    )

    print("\nPREPARATION RESULTS")
    print("=" * 65)

    print("Model:", model)

    print("Configuration:", configuration)

    print("Transcript segments:", len(segments))

    print("First timestamp:", segments[0]["timestamp"])

    print("Last timestamp:", segments[-1]["timestamp"])

    print(
        "Lecture chunks:",
        processing_limits["chunk_count"],
    )

    print(
        "Summarisation operations:",
        estimated_operations[
            "summarisation_operations"
        ],
    )

    print(
        "Maximum classification operations:",
        estimated_operations[
            "maximum_classification_operations"
        ],
    )

    print(
        "Topic grouping operations:",
        estimated_operations[
            "topic_grouping_operations"
        ],
    )

    print(
        "Maximum logical AI operations:",
        estimated_operations[
            "maximum_logical_ai_operations"
        ],
    )

    print("Original transcript unchanged: YES")

    print("Gemini API requests: 0")

    print("\nPrepared transcript:")
    print(TRANSCRIPT_PATH)

    print("\nPreparation manifest:")
    print(MANIFEST_PATH)

    print("\nManifest SHA-256:")
    print(hash_file(MANIFEST_PATH))

    print("\nLive lecture preparation completed successfully.")


if __name__ == "__main__":
    main()
