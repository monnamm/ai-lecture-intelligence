
from pathlib import Path

from panopto_loader import load_panopto_transcript


BACKEND_DIR = Path(__file__).resolve().parent.parent

TRANSCRIPT_PATH = (
    BACKEND_DIR
    / "data"
    / "real_lectures"
    / "automata_tutorial_12.txt"
)


def main():
    if not TRANSCRIPT_PATH.exists():
        raise FileNotFoundError(
            f"Transcript not found: {TRANSCRIPT_PATH}"
        )

    all_segments = load_panopto_transcript(TRANSCRIPT_PATH)

    sample_segments = load_panopto_transcript(
        TRANSCRIPT_PATH,
        max_minutes=15,
    )

    transcript_text = "\n".join(
        f"[{segment['timestamp']}] {segment['text']}"
        for segment in sample_segments
    )

    print("\nREAL LECTURE INSPECTION")
    print("=" * 60)

    print(f"Total segments: {len(all_segments)}")
    print(f"First 15 minutes: {len(sample_segments)}")
    print(f"Sample characters: {len(transcript_text)}")

    if sample_segments:
        print(
            f"First timestamp: "
            f"{sample_segments[0]['timestamp']}"
        )
        print(
            f"Last timestamp: "
            f"{sample_segments[-1]['timestamp']}"
        )

    print("\nFIRST FIVE SEGMENTS")
    print("-" * 60)

    for segment in sample_segments[:5]:
        print(
            f"[{segment['timestamp']}] "
            f"{segment['text']}"
        )

    print("\nLAST FIVE SEGMENTS")
    print("-" * 60)

    for segment in sample_segments[-5:]:
        print(
            f"[{segment['timestamp']}] "
            f"{segment['text']}"
        )

    print("\nInspection completed successfully.")


if __name__ == "__main__":
    main()
