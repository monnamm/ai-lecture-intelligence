
import re
import unicodedata


CONCEPT_ALIASES = {
    "finite_automaton": [
        "אוטומט סופי",
        "אוטומטים סופיים",
    ],
    "state_transition": [
        "מעבר בין מצבים",
        "מעבר בין המצבים",
        "פונקציית המעברים",
        "פונקציית מעברים",
    ],
    "accepting_state": [
        "מצב מקבל",
        "מצבים מקבלים",
    ],
}


def normalise_hebrew(text: str) -> str:
    text = unicodedata.normalize("NFKC", text)

    # Remove Hebrew vowel marks (niqqud).
    text = "".join(
        character
        for character in text
        if not (
            "\u0591" <= character <= "\u05C7"
            and unicodedata.category(character) == "Mn"
        )
    )

    text = re.sub(r"[^\w\s]", " ", text)
    return " ".join(text.split()).casefold()


def match_concept(name: str) -> str | None:
    normalised_name = normalise_hebrew(name)

    for concept_id, aliases in CONCEPT_ALIASES.items():
        for alias in aliases:
            if normalised_name == normalise_hebrew(alias):
                return concept_id

    return None
