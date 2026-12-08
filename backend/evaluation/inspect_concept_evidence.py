
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from evaluation.panopto_loader import load_panopto_transcript


TRANSCRIPT_PATH = (
    BACKEND_DIR
    / "data"
    / "real_lectures"
    / "automata_tutorial_12.txt"
)

TARGETS = {
    "Word acceptance": "00:13:46",
    "Accepting run": "00:23:15",
    "Accepting states": "00:27:41",
}

CONTEXT_SECONDS = 45


def timestamp_to_seconds(timestamp):
    hours, minutes, seconds = map(
        int,
        timestamp.split(":"),
    )

    return (
        hours * 3600
        + minutes * 60
        + seconds
    )


def main():
    segments = load_panopto_transcript(
        TRANSCRIPT_PATH,
        max_minutes=30,
    )

    print("\nSOURCE EVIDENCE INSPECTION")
    print("=" * 60)

    for concept_name, timestamp in TARGETS.items():
        target_seconds = timestamp_to_seconds(
            timestamp
        )

        print(f"\nCONCEPT: {concept_name}")
        print(f"TARGET: {timestamp}")
        print("-" * 60)

        matching_segments = [
            segment
            for segment in segments
            if abs(
                segment["start_seconds"]
                - target_seconds
            ) <= CONTEXT_SECONDS
        ]

        if not matching_segments:
            print("No nearby transcript segments found.")
            continue

        for segment in matching_segments:
            print(
                f"[{segment['timestamp']}] "
                f"{segment['text']}"
            )

    print("\nEvidence inspection completed.")


if __name__ == "__main__":
    main()
