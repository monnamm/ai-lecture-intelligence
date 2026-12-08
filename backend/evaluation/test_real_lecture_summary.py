
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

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
    # Step 1: Load the first 15 minutes
    segments = load_panopto_transcript(
        TRANSCRIPT_PATH,
        max_minutes=15,
    )

    if not segments:
        raise ValueError("No transcript segments found.")

    # Step 2: Prepare timestamped transcript
    transcript = "\n".join(
        f"[{segment['timestamp']}] {segment['text']}"
        for segment in segments
    )

    print("REAL LECTURE SUMMARY TEST")
    print("=" * 60)
    print(f"Segments: {len(segments)}")
    print(f"Characters: {len(transcript)}")

    # Step 3: Send the real lecture to Gemini
    print("\nGenerating summary with Gemini...", flush=True)

    summary = summarise_lecture(transcript)

    # Step 4: Display summary
    print("\nGENERATED SUMMARY")
    print("=" * 60)
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    # Step 5: Validate timestamps
    validation = validate_summary_timestamps(
        summary,
        segments,
    )

    print("\nTIMESTAMP VALIDATION")
    print("-" * 60)

    print(
        f"Valid timestamps: "
        f"{validation['valid_count']}/{validation['total']}"
    )

    print(
        f"All timestamps valid: "
        f"{validation['all_valid']}"
    )

    for result in validation["results"]:
        print(
            f"[{result['timestamp']}] "
            f"{result['concept']} "
            f"— valid: {result['valid']}"
        )

    print("\nReal lecture summary test completed.")


if __name__ == "__main__":
    main()
