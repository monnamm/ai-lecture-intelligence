
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from lecture_chunker import chunk_transcript
from lecture_merger import merge_chunk_summaries
from lecture_summariser import summarise_lecture
from evaluation.panopto_loader import load_panopto_transcript
from evaluation.timestamp_validator import validate_summary_timestamps


TRANSCRIPT_PATH = (
    BACKEND_DIR
    / "data"
    / "real_lectures"
    / "automata_tutorial_12.txt"
)


def main():
    segments = load_panopto_transcript(
        TRANSCRIPT_PATH,
        max_minutes=15,
    )

    chunks = chunk_transcript(segments, chunk_minutes=5)

    print("\nMERGED REAL LECTURE TEST")
    print("=" * 60)
    print(f"Segments: {len(segments)}")
    print(f"Chunks: {len(chunks)}")

    chunk_summaries = []

    for chunk in chunks:
        print(
            f"\nSummarising chunk {chunk['chunk_id']}...",
            flush=True,
        )

        summary = summarise_lecture(chunk["text"])

        validation = validate_summary_timestamps(
            summary,
            chunk["segments"],
        )

        if not validation["all_valid"]:
            raise ValueError(
                f"Invalid timestamps in chunk {chunk['chunk_id']}: "
                f"{validation['results']}"
            )

        chunk_summaries.append(
            {
                "chunk_id": chunk["chunk_id"],
                "lecture_summary": summary["lecture_summary"],
                "key_concepts": summary["key_concepts"],
            }
        )

    merged = merge_chunk_summaries(chunk_summaries)

    original_count = sum(
        len(chunk["key_concepts"])
        for chunk in chunk_summaries
    )

    print("\nMERGE RESULTS")
    print("=" * 60)
    print(f"Original concept entries: {original_count}")
    print(f"Unique concepts: {merged['concept_count']}")
    print(f"Duplicates removed: {original_count - merged['concept_count']}")

    print("\nFINAL CONCEPTS")
    print("-" * 60)

    for concept in merged["key_concepts"]:
        print(
            f"[{concept['timestamp']}] "
            f"{concept['concept']} "
            f"(ID: {concept['concept_id']})"
        )

    print("\nFULL MERGED OUTPUT")
    print("=" * 60)
    print(json.dumps(merged, ensure_ascii=False, indent=2))

    print("\nMerged real lecture test completed.")


if __name__ == "__main__":
    main()
