"""
Conservative experimental concept merger.

Prioritises academic information preservation.
Preserves mathematical notation.
Does not use external AI services.
"""

import unicodedata

from lecture_merger import timestamp_to_seconds


MERGER_VERSION = "2.1.0-experimental"


def normalise_knowledge_name(name):
    """
    Preserve mathematical symbols and Unicode distinctions.

    Normalise canonical Unicode, ASCII prose case,
    and whitespace.
    """

    name = unicodedata.normalize("NFC", name)

    # Preserve case in symbolic or mathematical names.
    if name.isascii() and all(
        character.isalpha() or character.isspace()
        for character in name
    ):
        # Single-letter variables and short identifiers
        # may be case-sensitive.
        words = name.split()

        if words and all(len(word) > 3 for word in words):
            name = name.lower()

    return " ".join(name.split())


def normalise_explanation(explanation):
    """
    Preserve mathematical notation, case and punctuation.
    Normalise canonical Unicode and whitespace only.
    """

    explanation = unicodedata.normalize(
        "NFC",
        explanation,
    )

    return " ".join(explanation.split())


def build_knowledge_identity(concept):
    return (
        normalise_knowledge_name(concept["concept"]),
        normalise_explanation(concept["explanation"]),
    )


def merge_chunk_summaries_conservative(
    chunk_summaries,
    merge_window_seconds=300,
):
    if (
        type(merge_window_seconds) is not int
        or merge_window_seconds < 0
    ):
        raise ValueError("Invalid merge window")

    candidates = []

    for chunk in chunk_summaries:
        for concept in chunk["key_concepts"]:
            candidates.append({
                "concept_id": normalise_knowledge_name(
                    concept["concept"]
                ),
                "concept": concept["concept"],
                "explanation": concept["explanation"],
                "timestamp": concept["timestamp"],
                "source_chunk": chunk["chunk_id"],
            })

    candidates.sort(
        key=lambda concept: timestamp_to_seconds(
            concept["timestamp"]
        )
    )

    retained = []
    retained_occurrences = {}

    for concept in candidates:
        identity = build_knowledge_identity(concept)

        current_seconds = timestamp_to_seconds(
            concept["timestamp"]
        )

        previous = retained_occurrences.get(
            identity,
            [],
        )

        is_duplicate = any(
            0 <= current_seconds - timestamp
            <= merge_window_seconds
            for timestamp in previous
        )

        if is_duplicate:
            continue

        retained.append(concept)

        retained_occurrences.setdefault(
            identity,
            [],
        ).append(current_seconds)

    return {
        "chunk_count": len(chunk_summaries),
        "concept_count": len(retained),
        "key_concepts": retained,
    }
