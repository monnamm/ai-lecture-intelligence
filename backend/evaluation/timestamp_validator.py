
def validate_summary_timestamps(summary, transcript_segments):
    """
    Check whether each generated concept timestamp exists
    in the original transcript.
    """

    valid_timestamps = {
        segment["timestamp"]
        for segment in transcript_segments
    }

    results = []

    for concept in summary["key_concepts"]:
        timestamp = concept["timestamp"]

        results.append({
            "concept": concept["concept"],
            "timestamp": timestamp,
            "valid": timestamp in valid_timestamps,
        })

    return {
        "all_valid": all(item["valid"] for item in results),
        "valid_count": sum(item["valid"] for item in results),
        "total": len(results),
        "results": results,
    }
