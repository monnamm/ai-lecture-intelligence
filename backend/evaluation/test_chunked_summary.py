
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from lecture_chunker import chunk_transcript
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

    chunks = chunk_transcript(
        segments,
        chunk_minutes=5,
    )

    print("\nCHUNKED REAL LECTURE SUMMARY")
    print("=" * 60)
    print(f"Total segments: {len(segments)}")
    print(f"Total chunks: {len(chunks)}")

    all_concepts = []
    chunk_summaries = []

    for chunk in chunks:
        print(
            f"\nSummarising chunk {chunk['chunk_id']} "
            f"({chunk['start_timestamp']} - "
            f"{chunk['end_timestamp']})...",
            flush=True,
        )

        summary = summarise_lecture(chunk["text"])

        validation = validate_summary_timestamps(
            summary,
            chunk["segments"],
        )

        chunk_summaries.append(
            {
                "chunk_id": chunk["chunk_id"],
                "start_timestamp": chunk["start_timestamp"],
                "end_timestamp": chunk["end_timestamp"],
                "lecture_summary": summary["lecture_summary"],
                "key_concepts": summary["key_concepts"],
                "timestamp_validation": validation,
            }
        )

        all_concepts.extend(summary["key_concepts"])

        print(
            f"Concepts: {len(summary['key_concepts'])} | "
            f"Valid timestamps: "
            f"{validation['valid_count']}/{validation['total']}"
        )

    print("\nALL EXTRACTED CONCEPTS")
    print("=" * 60)

    for concept in all_concepts:
        print(
            f"[{concept['timestamp']}] "
            f"{concept['concept']}"
        )

    print("\nCHUNK SUMMARIES")
    print("=" * 60)

    print(
        json.dumps(
            chunk_summaries,
            ensure_ascii=False,
            indent=2,
        )
    )

    print("\nChunked summarisation completed.")


if __name__ == "__main__":
    main()
