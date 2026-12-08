
def organise_concepts(merged_summary, classifications):
    """
    Organise merged lecture concepts by teaching depth.

    Keeps all concepts, including brief mentions and
    uncertain classifications.
    """

    classification_lookup = {
        (
            item["concept"],
            item["timestamp"],
        ): item
        for item in classifications
    }

    explained = []
    mentioned = []
    uncertain = []

    for concept in merged_summary["key_concepts"]:
        key = (
            concept["concept"],
            concept["timestamp"],
        )

        classification_result = classification_lookup.get(
            key,
            {},
        )

        classification = classification_result.get(
            "classification",
            "uncertain",
        )

        if classification not in {
            "explained",
            "mentioned",
            "uncertain",
        }:
            classification = "uncertain"

        enriched_concept = {
            **concept,
            "classification": classification,
            "classification_reasoning": (
                classification_result.get("reasoning", "")
            ),
            "evidence_timestamp": (
                classification_result.get("evidence_timestamp")
            ),
        }

        if classification == "explained":
            explained.append(enriched_concept)

        elif classification == "mentioned":
            mentioned.append(enriched_concept)

        else:
            uncertain.append(enriched_concept)

    return {
        "chunk_count": merged_summary["chunk_count"],
        "total_concepts": len(merged_summary["key_concepts"]),
        "explained_concepts": explained,
        "mentioned_concepts": mentioned,
        "uncertain_concepts": uncertain,
    }


import re
import unicodedata


TOPIC_GROUPS = {
    "extended_transitions": {
        "title": "פונקציית המעברים המשוכללת והוכחות",
        "keywords": [
            "delta star",
            "delta_star",
            "דלתא סטאר",
            "דלתא כוכב",
            "המעברים המשוכללת",
            "אינדוקציה",
            "שרשור מילים",
        ],
    },
    "nfa": {
        "title": "אוטומט סופי לא דטרמיניסטי (NFA)",
        "keywords": [
            "nfa",
            "לא דטרמיניסטי",
            "לא-דטרמיניסטי",
            "ריצות מרובות",
            "ריצה של אוטומט",
            "קבלה של מילה",
            "ריצה מקבלת",
            "המעברים ב-nfa",
        ],
    },
    "automaton_construction": {
        "title": "בניית אוטומט ומצבים מקבלים",
        "keywords": [
            "שפות l_k",
            "שפות lk",
            "שתי האותיות האחרונות",
            "שתי אותיות אחרונות",
            "מצבי האוטומט",
            "מצבים מקבלים",
            "מצב התחלתי",
        ],
    },
}


def normalise_topic_text(text: str) -> str:
    text = unicodedata.normalize(
        "NFKC",
        str(text),
    ).casefold()

    return re.sub(
        r"\s+",
        " ",
        text,
    ).strip()


def detect_topic_group(concept_name: str) -> str:
    normalised_name = normalise_topic_text(
        concept_name
    )

    for group_id, config in TOPIC_GROUPS.items():
        for keyword in config["keywords"]:
            if normalise_topic_text(keyword) in normalised_name:
                return group_id

    return "other"


def group_concepts_by_topic(
    organised_summary: dict,
) -> dict:
    """
    Group concepts into study sections without rewriting
    their explanations or changing their timestamps.

    Retains all teaching-depth classifications.
    """

    sections = {}

    for classification_key in (
        "explained_concepts",
        "mentioned_concepts",
        "uncertain_concepts",
    ):
        for concept in organised_summary.get(
            classification_key,
            [],
        ):
            group_id = detect_topic_group(
                concept["concept"]
            )

            if group_id not in sections:
                if group_id == "other":
                    title = "נושאים נוספים"
                else:
                    title = TOPIC_GROUPS[group_id]["title"]

                sections[group_id] = {
                    "group_id": group_id,
                    "title": title,
                    "concepts": [],
                }

            sections[group_id]["concepts"].append(
                concept.copy()
            )

    for section in sections.values():
        section["concepts"].sort(
            key=lambda item: item["timestamp"]
        )

    ordered_sections = sorted(
        sections.values(),
        key=lambda section: (
            section["concepts"][0]["timestamp"]
            if section["concepts"]
            else "99:99:99"
        ),
    )

    return {
        "chunk_count": organised_summary.get(
            "chunk_count"
        ),
        "total_concepts": organised_summary.get(
            "total_concepts"
        ),
        "section_count": len(ordered_sections),
        "sections": ordered_sections,
    }
