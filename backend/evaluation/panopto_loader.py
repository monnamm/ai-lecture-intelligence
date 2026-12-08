
import re
from pathlib import Path


TIMESTAMP_PATTERN = re.compile(
    r"^\[(\d{1,2}:\d{2}(?::\d{2})?)\]\s*(.*)$"
)


def timestamp_to_seconds(timestamp):
    parts = [int(part) for part in timestamp.split(":")]

    if len(parts) == 2:
        minutes, seconds = parts
        return minutes * 60 + seconds

    if len(parts) == 3:
        hours, minutes, seconds = parts
        return hours * 3600 + minutes * 60 + seconds

    raise ValueError(f"Invalid timestamp: {timestamp}")


def seconds_to_timestamp(seconds):
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)

    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"


def load_panopto_transcript(file_path, max_minutes=None):
    file_path = Path(file_path)

    content = file_path.read_text(encoding="utf-8")

    segments = []
    max_seconds = (
        max_minutes * 60
        if max_minutes is not None
        else None
    )

    for line in content.splitlines():
        match = TIMESTAMP_PATTERN.match(line.strip())

        if not match:
            continue

        raw_timestamp, text = match.groups()
        seconds = timestamp_to_seconds(raw_timestamp)

        if max_seconds is not None and seconds >= max_seconds:
            continue

        if not text.strip():
            continue

        segments.append({
            "timestamp": seconds_to_timestamp(seconds),
            "start_seconds": seconds,
            "text": text.strip(),
        })

    return segments
