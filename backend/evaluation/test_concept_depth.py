
import json
from pathlib import Path

from concept_depth import classify_concept_depth
from panopto_loader import load_panopto_transcript


BACKEND_DIR = Path(__file__).resolve().parent.parent

TRANSCRIPT_PATH = (
    BACKEND_DIR
    / "data"
    / "real_lectures"
    / "automata_tutorial_12.txt"
)


def main():
    segments = load_panopto_transcript(
        TRANSCRIPT_PATH,
        max_minutes=5,
    )

    transcript = "\n".join(
        f"[{segment['timestamp']}] {segment['text']}"
        for segment in segments
    )

    concepts = [
        {
            "concept": "מעברי אפסילון",
            "timestamp": "00:01:32",
        },
        {
            "concept": "פונקציית המעברים המשוכללת (delta star)",
            "timestamp": "00:03:46",
        },
    ]

    print("\nCONCEPT DEPTH TEST")
    print("=" * 60)

    for concept in concepts:
        print(
            f"\nClassifying: {concept['concept']}",
            flush=True,
        )

        result = classify_concept_depth(
            concept,
            transcript,
        )

        print(
            json.dumps(
                result,
                ensure_ascii=False,
                indent=2,
            )
        )

    print("\nConcept depth test completed.")


if __name__ == "__main__":
    main()
