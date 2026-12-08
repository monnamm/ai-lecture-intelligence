
import json
import re
import sys
import time
import hashlib
from pathlib import Path

from google.genai.errors import ClientError, ServerError

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from lecture_chunker import chunk_transcript
from lecture_merger import merge_chunk_summaries
from lecture_organiser import organise_concepts
from lecture_summariser import (
    summarise_lecture,
    AIServiceUnavailableError,
)
from evaluation.panopto_loader import load_panopto_transcript
from evaluation.timestamp_validator import validate_summary_timestamps
from evaluation.concept_depth import classify_concept_depth


# ============================================================
# CONFIGURATION
# ============================================================

MAX_MINUTES = 30
CHUNK_MINUTES = 5

# New cache version for the improved summarisation prompt.
CACHE_VERSION = "v2_explanation_quality"

TRANSCRIPT_PATH = (
    BACKEND_DIR
    / "data"
    / "real_lectures"
    / "automata_tutorial_12.txt"
)

OUTPUT_PATH = (
    BACKEND_DIR
    / "data"
    / "real_lectures"
    / f"structured_summary_{MAX_MINUTES}min_v2.json"
)

CACHE_DIR = (
    BACKEND_DIR
    / "data"
    / "real_lectures"
    / "summary_cache"
)


# ============================================================
# CACHE MANAGEMENT
# ============================================================

def cache_path(prefix, content):
    fingerprint = hashlib.sha256(
        (
            CACHE_VERSION + "\n" + content
        ).encode("utf-8")
    ).hexdigest()

    return CACHE_DIR / f"{prefix}_{fingerprint}.json"


def read_cache(path):
    if not path.exists():
        return None

    return json.loads(
        path.read_text(encoding="utf-8")
    )


def save_json(path, data):
    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = path.with_suffix(".tmp")

    temporary_path.write_text(
        json.dumps(
            data,
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    temporary_path.replace(path)


# ============================================================
# GEMINI RETRY HANDLING
# ============================================================

def get_retry_delay(error):
    """
    Extract Gemini's suggested retry delay from a 429 error.
    Fall back to 60 seconds if unavailable.
    """
    message = str(error)

    match = re.search(
        r"Please retry in ([\d.]+)s",
        message,
    )

    if match:
        return max(
            1,
            float(match.group(1)) + 2,
        )

    match = re.search(
        r"'retryDelay': '(\d+)s'",
        message,
    )

    if match:
        return int(match.group(1)) + 2

    return 60


def call_with_rate_limit_retry(
    function,
    max_attempts=5,
):
    """
    Handle Gemini:
    - HTTP 429: rate limit
    - HTTP 503: temporary overload
    - AIServiceUnavailableError: summariser retries exhausted
    """

    for attempt in range(max_attempts):
        try:
            return function()

        except (
            ClientError,
            ServerError,
            AIServiceUnavailableError,
        ) as error:

            if isinstance(error, AIServiceUnavailableError):
                error_code = 503
            else:
                error_code = error.code

            if error_code not in (429, 503):
                raise

            if attempt == max_attempts - 1:
                raise RuntimeError(
                    f"Gemini remained unavailable after "
                    f"{max_attempts} attempts "
                    f"(HTTP {error_code}). "
                    "Cached results are preserved. "
                    "Try again later."
                ) from error

            if error_code == 429:
                delay = get_retry_delay(error)
                reason = "Rate limit reached"

            else:
                delay = min(
                    2 ** (attempt + 2),
                    60,
                )
                reason = "Model temporarily overloaded"

            print(
                f"\nGemini: {reason} "
                f"(HTTP {error_code}). "
                f"Waiting {delay:.1f} seconds "
                f"before retrying...",
                flush=True,
            )

            time.sleep(delay)

    raise RuntimeError("Unexpected retry failure")


# ============================================================
# CHUNK SUMMARISATION
# ============================================================

def get_chunk_summary(chunk):
    path = cache_path(
        "summary",
        chunk["text"],
    )

    cached = read_cache(path)

    if cached is not None:
        validation = validate_summary_timestamps(
            cached,
            chunk["segments"],
        )

        if validation["all_valid"]:
            print(
                f"Chunk {chunk['chunk_id']}: "
                "loaded from cache."
            )
            return cached

        print(
            "Cached summary has invalid timestamps; "
            "regenerating."
        )

    print(
        f"\nSummarising chunk {chunk['chunk_id']}...",
        flush=True,
    )

    summary = call_with_rate_limit_retry(
        lambda: summarise_lecture(
            chunk["text"]
        )
    )

    validation = validate_summary_timestamps(
        summary,
        chunk["segments"],
    )

    if not validation["all_valid"]:
        raise ValueError(
            f"Invalid timestamps in "
            f"chunk {chunk['chunk_id']}"
        )

    save_json(
        path,
        summary,
    )

    print(
        f"Chunk {chunk['chunk_id']}: "
        "saved to cache."
    )

    return summary


# ============================================================
# CONCEPT CLASSIFICATION
# ============================================================

def get_concept_classification(
    concept,
    chunk,
):
    cache_input = json.dumps(
        {
            "concept": concept["concept"],
            "timestamp": concept["timestamp"],
            "transcript": chunk["text"],
        },
        ensure_ascii=False,
        sort_keys=True,
    )

    path = cache_path(
        "classification",
        cache_input,
    )

    cached = read_cache(path)

    if cached is not None:
        print(
            "Classification loaded from cache: "
            f"{concept['concept']}"
        )
        return cached

    print(
        f"\nClassifying: {concept['concept']}",
        flush=True,
    )

    result = call_with_rate_limit_retry(
        lambda: classify_concept_depth(
            concept,
            chunk["text"],
            max_retries=1,
        )
    )

    save_json(
        path,
        result,
    )

    print(
        f"Result: {result['classification']} "
        "(saved to cache)"
    )

    return result


# ============================================================
# MAIN PIPELINE
# ============================================================

def main():
    print(
        "\nSTRUCTURED LECTURE SUMMARY"
    )
    print("=" * 60)

    print(
        f"Evaluation duration: "
        f"{MAX_MINUTES} minutes"
    )

    print(
        f"Chunk duration: "
        f"{CHUNK_MINUTES} minutes"
    )

    # Step 1: Load the real transcript.
    segments = load_panopto_transcript(
        TRANSCRIPT_PATH,
        max_minutes=MAX_MINUTES,
    )

    # Step 2: Split transcript into chunks.
    chunks = chunk_transcript(
        segments,
        chunk_minutes=CHUNK_MINUTES,
    )

    print(
        f"Transcript segments: {len(segments)}"
    )

    print(
        f"Chunks: {len(chunks)}"
    )

    CACHE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    # Step 3: Summarise each chunk.
    chunk_summaries = []

    for chunk in chunks:
        summary = get_chunk_summary(
            chunk
        )

        chunk_summaries.append(
            {
                "chunk_id": chunk["chunk_id"],
                "lecture_summary": summary[
                    "lecture_summary"
                ],
                "key_concepts": summary[
                    "key_concepts"
                ],
            }
        )

    # Step 4: Merge duplicate concepts.
    merged = merge_chunk_summaries(
        chunk_summaries
    )

    print(
        "\nMERGE RESULTS"
    )
    print("-" * 60)

    print(
        f"Unique concepts: "
        f"{merged['concept_count']}"
    )

    # Step 5: Classify teaching depth.
    classifications = []

    for concept in merged["key_concepts"]:
        source_chunk = next(
            chunk
            for chunk in chunks
            if chunk["chunk_id"]
            == concept["source_chunk"]
        )

        result = get_concept_classification(
            concept,
            source_chunk,
        )

        classifications.append(
            result
        )

    # Step 6: Organise the concepts.
    structured = organise_concepts(
        merged,
        classifications,
    )

    # Step 7: Add section summaries.
    structured["section_summaries"] = [
        {
            "chunk_id": chunk["chunk_id"],
            "start_timestamp": chunk[
                "start_timestamp"
            ],
            "end_timestamp": chunk[
                "end_timestamp"
            ],
            "summary": summary[
                "lecture_summary"
            ],
        }
        for chunk, summary in zip(
            chunks,
            chunk_summaries,
        )
    ]

    # Step 8: Save the final output.
    save_json(
        OUTPUT_PATH,
        structured,
    )

    # Step 9: Display results.
    print(
        "\nFINAL RESULTS"
    )
    print("=" * 60)

    for category in (
        "explained_concepts",
        "mentioned_concepts",
        "uncertain_concepts",
    ):
        concepts = structured[
            category
        ]

        print(
            f"\n{category.upper()}: "
            f"{len(concepts)}"
        )

        for concept in concepts:
            print(
                f"[{concept['timestamp']}] "
                f"{concept['concept']}"
            )

    print(
        f"\nSaved to: {OUTPUT_PATH}"
    )

    print(
        "\nStructured summary completed."
    )


if __name__ == "__main__":
    main()
