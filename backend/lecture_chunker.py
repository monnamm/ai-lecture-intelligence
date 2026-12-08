
def chunk_transcript(segments, chunk_minutes=5):
    """
    Divide timestamped transcript segments into fixed-duration chunks.

    Each segment must contain:
        timestamp: str (HH:MM:SS)
        start_seconds: int
        text: str

    Returns a list of chunks, each containing:
        chunk_id
        start_timestamp
        end_timestamp
        segment_count
        segments
        text
    """

    if chunk_minutes <= 0:
        raise ValueError("chunk_minutes must be greater than zero")

    if not segments:
        return []

    chunk_seconds = chunk_minutes * 60

    sorted_segments = sorted(
        segments,
        key=lambda segment: segment["start_seconds"],
    )

    chunks = []
    current_segments = []
    current_bucket = None

    def save_chunk():
        if not current_segments:
            return

        chunk_id = len(chunks) + 1

        text = "\n".join(
            f"[{segment['timestamp']}] {segment['text']}"
            for segment in current_segments
        )

        chunks.append(
            {
                "chunk_id": chunk_id,
                "start_timestamp": current_segments[0]["timestamp"],
                "end_timestamp": current_segments[-1]["timestamp"],
                "segment_count": len(current_segments),
                "segments": current_segments.copy(),
                "text": text,
            }
        )

    for segment in sorted_segments:
        bucket = int(segment["start_seconds"] // chunk_seconds)

        if current_bucket is None:
            current_bucket = bucket

        if bucket != current_bucket:
            save_chunk()
            current_segments = []
            current_bucket = bucket

        current_segments.append(segment)

    save_chunk()

    return chunks
