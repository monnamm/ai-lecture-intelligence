
from pathlib import Path

from panopto_loader import (
    load_panopto_transcript,
    timestamp_to_seconds,
    seconds_to_timestamp,
)


def test_timestamp_conversion():
    assert timestamp_to_seconds("3:46") == 226
    assert timestamp_to_seconds("1:03:15") == 3795

    assert seconds_to_timestamp(226) == "00:03:46"
    assert seconds_to_timestamp(3795) == "01:03:15"


def test_transcript_loading():
    sample = """Lecture Title: Test
Total Transcript Lines: 3

FULL TRANSCRIPT

[0:00] שלום לכולם.
[3:46] דלתא סטאר.
[1:03:15] הוכחה.
"""

    sample_path = Path(__file__).parent / "_sample_panopto.txt"

    try:
        sample_path.write_text(sample, encoding="utf-8")

        all_segments = load_panopto_transcript(sample_path)

        assert len(all_segments) == 3
        assert all_segments[1]["timestamp"] == "00:03:46"
        assert all_segments[2]["timestamp"] == "01:03:15"

        first_15_minutes = load_panopto_transcript(
            sample_path,
            max_minutes=15,
        )

        assert len(first_15_minutes) == 2

    finally:
        sample_path.unlink(missing_ok=True)


if __name__ == "__main__":
    test_timestamp_conversion()
    test_transcript_loading()

    print("Panopto loader tests passed.")
