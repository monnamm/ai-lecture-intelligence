
def format_transcript_for_ai(transcript_record: dict) -> str:
    segments = transcript_record.get("segments", [])

    if not segments:
        raise ValueError("Transcript contains no segments")

    formatted_lines = []

    for segment in segments:
        timestamp = segment["timestamp"]
        text = segment["text"].strip()

        if not text:
            continue

        formatted_lines.append(f"[{timestamp}] {text}")

    if not formatted_lines:
        raise ValueError("Transcript contains no usable text")

    return "\n".join(formatted_lines)
