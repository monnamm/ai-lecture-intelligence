
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from lecture_chunker import chunk_transcript
from evaluation.panopto_loader import load_panopto_transcript


TRANSCRIPT_PATH = (
    BACKEND_DIR
    / "data"
    / "real_lectures"
    / "automata_tutorial_12.txt"
)


def test_chunking():
    segments = load_panopto_transcript(TRANSCRIPT_PATH)

    chunks = chunk_transcript(
        segments,
        chunk_minutes=5,
    )

    print("\nLECTURE CHUNKING TEST")
    print("=" * 60)

    print(f"Original segments: {len(segments)}")
    print(f"Generated chunks: {len(chunks)}")

    print("\nCHUNK OVERVIEW")
    print("-" * 60)

    for chunk in chunks:
        print(
            f"Chunk {chunk['chunk_id']:02d}: "
            f"{chunk['start_timestamp']} - "
            f"{chunk['end_timestamp']} | "
            f"{chunk['segment_count']} segments"
        )

    # Verify no segments were lost
    total_chunked_segments = sum(
        chunk["segment_count"]
        for chunk in chunks
    )

    assert total_chunked_segments == len(segments)

    # Verify original segment order and content
    reconstructed = [
        segment
        for chunk in chunks
        for segment in chunk["segments"]
    ]

    assert reconstructed == segments

    # Verify every chunk stays within one time bucket
    for chunk in chunks:
        bucket_ids = {
            segment["start_seconds"] // 300
            for segment in chunk["segments"]
        }

        assert len(bucket_ids) == 1

    # Verify chunk IDs
    assert [
        chunk["chunk_id"]
        for chunk in chunks
    ] == list(range(1, len(chunks) + 1))

    print("\nAll chunking checks passed.")


if __name__ == "__main__":
    test_chunking()
