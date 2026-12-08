
import re
import unicodedata


CONCEPT_ALIASES = {
    "delta_star": [
        "delta star",
        "דלתא סטאר",
        "דלתא כוכב",
        "פונקציית המעברים המשוכללת",
        "פונקציית המעבר הכוכב",
    ],

    "induction_proof": [
        "הוכחה באינדוקציה",
        "הוכחה באינדוקציה על מילים",
        "הוכחת טענה באינדוקציה",
        "הוכחת טענה באמצעות אינדוקציה",
        "אינדוקציה על מילים",
        "proof by induction",
    ],

    "word_acceptance": [
        "קבלה של מילה",
        "קבלת מילה",
        "אוטומט מקבל מילה",
        "word acceptance",
    ],
    "recursive_definition": [
        "הגדרה רקורסיבית",
        "הגדרתה הרקורסיבית",
        "recursive definition",
    ],
    "epsilon_transitions": [
        "מעברי אפסילון",
        "מעבר אפסילון",
        "epsilon transitions",
    ],
    "dfa_nfa_comparison": [
        "השוואה בין dfa ל nfa",
        "השוואה בין nfa ל dfa",
        "dfa vs nfa",
        "nfa vs dfa",
    ],
}


def normalise_concept_name(name):
    name = unicodedata.normalize("NFKC", name)
    name = name.casefold()

    name = re.sub(
        r"[^\w\s]",
        " ",
        name,
        flags=re.UNICODE,
    )

    name = re.sub(r"\s+", " ", name)

    return name.strip()


def contains_alias(text, alias):
    """
    Match an alias as a complete sequence of words,
    rather than an arbitrary substring.
    """

    pattern = (
        r"(?<!\w)"
        + re.escape(alias)
        + r"(?!\w)"
    )

    return re.search(pattern, text) is not None


def resolve_concept_id(name):
    normalised = normalise_concept_name(name)

    for concept_id, aliases in CONCEPT_ALIASES.items():
        for alias in aliases:
            normalised_alias = normalise_concept_name(alias)

            if contains_alias(
                normalised,
                normalised_alias,
            ):
                return concept_id

    return normalised



def timestamp_to_seconds(timestamp):
    hours, minutes, seconds = map(
        int,
        timestamp.split(":"),
    )

    return hours * 3600 + minutes * 60 + seconds


def merge_chunk_summaries(
    chunk_summaries,
    merge_window_seconds=300,
):
    candidates = []

    for chunk in chunk_summaries:
        for concept in chunk["key_concepts"]:
            candidates.append({
                "concept_id": resolve_concept_id(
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

    merged_concepts = []
    occurrences_by_id = {}

    for concept in candidates:
        concept_id = concept["concept_id"]
        current_seconds = timestamp_to_seconds(
            concept["timestamp"]
        )

        previous_occurrences = occurrences_by_id.get(
            concept_id,
            [],
        )

        is_duplicate = any(
            abs(current_seconds - previous_seconds)
            <= merge_window_seconds
            for previous_seconds in previous_occurrences
        )

        if not is_duplicate:
            merged_concepts.append(concept)

        previous_occurrences.append(current_seconds)

        occurrences_by_id[concept_id] = previous_occurrences

    return {
        "chunk_count": len(chunk_summaries),
        "concept_count": len(merged_concepts),
        "key_concepts": merged_concepts,
    }
