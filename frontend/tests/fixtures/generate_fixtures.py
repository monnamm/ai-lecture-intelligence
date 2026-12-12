"""Generate original, synthetic academic fixtures.

No private lecture files are read.
No external services or AI requests are required.
"""

import json
from pathlib import Path

OUTPUT = Path(__file__).resolve().parent

LECTURE_A = "00000000-0000-4000-8000-000000000101"
LECTURE_B = "00000000-0000-4000-8000-000000000002"

TOPICS = [
    (
        "Algorithm fundamentals",
        [
            (
                "Algorithm",
                "An algorithm is a finite sequence of "
                "well-defined computational instructions.",
            ),
            (
                "Input",
                "An input supplies the data on which "
                "an algorithm operates.",
            ),
            (
                "Output",
                "An output represents the result "
                "produced by an algorithm.",
            ),
            (
                "Correctness",
                "A correct algorithm satisfies its "
                "specification for every valid input.",
            ),
            (
                "Termination",
                "Termination requires an algorithm "
                "to finish after finitely many steps.",
            ),
        ],
    ),
    (
        "Complexity analysis",
        [
            (
                "Time complexity",
                "Time complexity describes how the "
                "number of operations grows with input size.",
            ),
            (
                "Space complexity",
                "Space complexity describes memory "
                "requirements as input size increases.",
            ),
            (
                "Big O notation",
                "Big O expresses an asymptotic upper "
                "bound on the growth of a function.",
            ),
            (
                "Linear complexity",
                "Linear complexity grows proportionally "
                "to the input size, such as $O(n)$.",
            ),
            (
                "Quadratic complexity",
                "Quadratic complexity grows with the "
                "square of input size, such as $O(n^2)$.",
            ),
        ],
    ),
    (
        "Searching and sorting",
        [
            (
                "Linear search",
                "Linear search examines elements "
                "sequentially until a target is found.",
            ),
            (
                "Binary search",
                "Binary search repeatedly halves a "
                "sorted search interval.",
            ),
            (
                "Selection sort",
                "Selection sort repeatedly selects "
                "the smallest remaining element.",
            ),
            (
                "Insertion sort",
                "Insertion sort builds a sorted prefix "
                "by inserting elements into position.",
            ),
        ],
    ),
]

def timestamp(seconds):
    hours, remainder = divmod(seconds, 3600)
    minutes, seconds = divmod(remainder, 60)

    return f"{hours:02}:{minutes:02}:{seconds:02}"


def write_json(name, data):
    path = OUTPUT / name

    path.write_text(
        json.dumps(
            data,
            indent=2,
            ensure_ascii=False,
        ) + "\n",
        encoding="utf-8",
    )

    print(f"[CREATED] {name}")


def generate(lecture_id, title, prefix):
    flat = [
        concept
        for _, concepts in TOPICS
        for concept in concepts
    ]

    segments = []

    for index in range(229):
        concept, explanation = flat[
            index % len(flat)
        ]

        seconds = index * 15

        text = (
            f"Synthetic example {index + 1}: "
            f"{concept}. {explanation}"
        )

        segments.append({
            "timestamp": timestamp(seconds),
            "start_seconds": seconds,
            "text": text,
        })

    original_transcript = "\n".join(
        f'{s["timestamp"]} {s["text"]}'
        for s in segments
    )

    lecture = {
        "id": lecture_id,
        "lecture_title": title,
        "language": "en",
        "original_transcript": original_transcript,
        "segment_count": len(segments),
        "segments": segments,
    }

    sections = []
    concept_index = 0

    for section_index, (section_title, items) in enumerate(
        TOPICS, start=1
    ):
        concepts = []

        for concept, explanation in items:
            segment_index = concept_index * 16
            segment = segments[segment_index]

            seconds = segment["start_seconds"]
            chunk = seconds // 600 + 1

            concepts.append({
                "concept_id": f"concept-{concept_index + 1:03}",
                "concept": concept,
                "explanation": explanation,
                "timestamp": segment["timestamp"],
                "source_chunk": chunk,
                "classification": "explained",
                "classification_reasoning":
                    "Explicitly explained in the synthetic lecture.",
                "evidence_timestamp": segment["timestamp"],
            })

            # Ensure evidence text matches its concept.
            segment["text"] = (
                f"Synthetic evidence: "
                f"{concept}. {explanation}"
            )

            concept_index += 1

        sections.append({
            "section_id": f"section-{section_index:03}",
            "title": section_title,
            "concept_count": len(concepts),
            "start_timestamp": concepts[0]["timestamp"],
            "last_concept_timestamp": concepts[-1]["timestamp"],
            "concepts": concepts,
        })

    lecture["original_transcript"] = "\n".join(
        f'{s["timestamp"]} {s["text"]}'
        for s in segments
    )

    all_concepts = [
        concept
        for section in sections
        for concept in section["concepts"]
    ]

    chunk_summaries = []

    for chunk_id in range(1, 7):
        start = (chunk_id - 1) * 600
        end = chunk_id * 600

        chunk_segments = [
            segment
            for segment in segments
            if start <= segment["start_seconds"] < end
        ]

        chunk_concepts = [
            {
                "concept": concept["concept"],
                "explanation": concept["explanation"],
                "timestamp": concept["timestamp"],
            }
            for concept in all_concepts
            if concept["source_chunk"] == chunk_id
        ]

        assert chunk_segments

        chunk_summaries.append({
            "chunk_id": chunk_id,
            "start_timestamp":
                chunk_segments[0]["timestamp"],
            "end_timestamp":
                chunk_segments[-1]["timestamp"],
            "segment_count": len(chunk_segments),
            "lecture_summary":
                f"Synthetic algorithms lecture, chunk {chunk_id}.",
            "key_concepts": chunk_concepts,
            "processing_time_seconds": 0.1,
        })

    total = len(all_concepts)
    chunk_count = len(chunk_summaries)

    processing_limits = {
        "valid": True,
        "segment_count": len(segments),
        "original_segment_count": len(segments),
        "original_character_count":
            len(lecture["original_transcript"]),
        "segment_character_count":
            sum(len(s["text"]) for s in segments),
        "first_timestamp_seconds":
            segments[0]["start_seconds"],
        "last_timestamp_seconds":
            segments[-1]["start_seconds"],
        "transcript_span_seconds":
            segments[-1]["start_seconds"]
            - segments[0]["start_seconds"],
        "chunk_minutes": 10,
        "chunk_count": chunk_count,
        "estimated_operations": {
            "summarisation_operations": chunk_count,
            "maximum_classification_operations": total,
            "topic_grouping_operations": 1,
            "maximum_logical_ai_operations":
                chunk_count + total + 1,
        },
        "limits": {
            "maximum_lecture_minutes": 120,
            "maximum_transcript_segments": 5000,
            "maximum_transcript_characters": 500000,
            "maximum_chunks": 12,
            "maximum_logical_ai_operations": 1000,
        },
    }

    eligibility = {
        "transcript_id": lecture_id,
        "eligible": True,
        "processing_limits": processing_limits,
        "reason": None,
    }

    guide = {
        "transcript_id": lecture_id,
        "lecture_title": title,
        "language": "en",
        "processing_limits": processing_limits,
        "study_guide": {
            "pipeline_version": "1.1.0",
            "status": "success",
            "model": "synthetic-test-model",
            "configuration": "synthetic-test",
            "transcript": {
                "segment_count": len(segments),
                "first_timestamp":
                    segments[0]["timestamp"],
                "last_timestamp":
                    segments[-1]["timestamp"],
            },
            "chunk_count": chunk_count,
            "chunk_summaries": chunk_summaries,
            "total_concepts": total,
            "classification_counts": {
                "explained": total,
                "mentioned": 0,
                "uncertain": 0,
            },
            "section_count": len(sections),
            "sections": sections,
            "validation": {
                "all_concept_timestamps_valid": True,
                "all_non_null_evidence_timestamps_valid": True,
                "validated_concepts": total,
                "missing_evidence_count": 0,
                "concept_integrity": {
                    "valid": True,
                    "expected_concepts": total,
                    "retained_concepts": total,
                    "missing_concepts": 0,
                    "unknown_concepts": 0,
                    "duplicate_concepts": 0,
                    "modified_concept_records": 0,
                    "concept_retention": 1,
                },
            },
            "processing_metadata": {
                "merger_version": "1.0.0",
                "merger_method": "synthetic",
                "total_processing_time_seconds": 0.6,
            },
        },
    }

    assert len(segments) == 229
    assert len(sections) == 3
    assert len(all_concepts) == 14
    assert chunk_count == 6

    assert len({
        c["concept_id"]
        for c in all_concepts
    }) == total

    assert sum(
        c["segment_count"]
        for c in chunk_summaries
    ) == len(segments)

    assert all(
        c["evidence_timestamp"] in {
            segment["timestamp"]
            for segment in segments
        }
        for c in all_concepts
    )

    suffix = "_b" if prefix == "concurrency" else ""

    write_json(
        f"{prefix}_lecture{suffix}.json",
        lecture,
    )

    write_json(
        f"{prefix}_eligibility{suffix}.json",
        eligibility,
    )

    write_json(
        f"{prefix}_study_guide{suffix}.json",
        guide,
    )

    print(f"[PASS] {title}: 229 segments, 14 concepts, 6 chunks")


if __name__ == "__main__":
    generate(
        LECTURE_A,
        "Synthetic Algorithms — Lecture A",
        "automata",
    )

    generate(
        LECTURE_B,
        "Synthetic Algorithms — Lecture B",
        "concurrency",
    )

    print("[PASS] Synthetic fixture generation completed")
