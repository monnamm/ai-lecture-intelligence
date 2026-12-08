
import json
import re
import sys
import unicodedata
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BACKEND_DIR))

from lecture_merger import resolve_concept_id


SUMMARY_PATH = (
    BACKEND_DIR
    / "data"
    / "real_lectures"
    / "structured_summary_30min.json"
)

REFERENCE_PATH = (
    BACKEND_DIR
    / "evaluation"
    / "explanation_quality_reference.json"
)


# Each requirement has alternative phrases.
# A requirement passes when at least one phrase matches.
REQUIREMENT_RULES = {
    "word_acceptance": {
        0: [
            "מצב התחלתי",
            "המצב ההתחלתי",
            "q0",
            "q 0",
            "אפס",
        ],
        1: [
            "delta star",
            "דלתא סטאר",
            "דלתא כוכב",
            "פונקציית המעברים המשוכללת",
        ],
        2: [
            "מצב מקבל",
            "למצב מקבל",
            "מצבים מקבלים",
            "מצבי קבלה",
        ],
    },
    "accepting_run": {
        0: [
            "כמה ריצות",
            "מספר ריצות",
            "ריצות שונות",
            "ריצות אפשריות",
        ],
        1: [
            "קיימת ריצה מקבלת",
            "לפחות ריצה מקבלת אחת",
            "לפחות ריצה אחת מקבלת",
        ],
        2: [
            "לא כל הריצות",
            "לא חייב שכל הריצות",
            "אין צורך שכל הריצות",
            "מספיק ריצה אחת",
        ],
    },
    "accepting_states": {
        0: [
            "שתי האותיות האחרונות",
            "שתי אותיות אחרונות",
        ],
        1: [
            "האות השנייה לפני הסוף",
            "האות השניה לפני הסוף",
        ],
    },
}



REFERENCE_CONCEPT_NAMES = {
    "word_acceptance": [
        "הגדרת קבלת מילה על ידי אוטומט",
    ],
    "accepting_run": [
        "ריצה מקבלת",
    ],
    "accepting_states": [
        "מצבים מקבלים",
    ],
}


def matches_reference_concept(concept, concept_id):
    name = concept["concept"]

    if resolve_concept_id(name) == concept_id:
        return True

    return any(
        normalise(name) == normalise(alias)
        for alias in REFERENCE_CONCEPT_NAMES.get(
            concept_id, []
        )
    )


def normalise(text):
    text = unicodedata.normalize(
        "NFKC",
        str(text),
    ).casefold()

    text = re.sub(
        r"[^\w\u0590-\u05ff]+",
        " ",
        text,
    )

    return " ".join(text.split())


def phrase_present(text, phrase):
    text = normalise(text)
    phrase = normalise(phrase)

    return re.search(
        rf"(?<!\w){re.escape(phrase)}(?!\w)",
        text,
    ) is not None


def evaluate_concept(concept, reference):
    concept_id = reference["concept_id"]
    explanation = concept.get(
        "explanation", ""
    )

    rules = REQUIREMENT_RULES.get(
        concept_id,
        {},
    )

    results = []

    for index, requirement in enumerate(
        reference["required_information"]
    ):
        phrases = rules.get(index, [])

        matched = any(
            phrase_present(
                explanation,
                phrase,
            )
            for phrase in phrases
        )

        results.append(
            {
                "requirement": requirement,
                "matched": matched,
            }
        )

    matched_count = sum(
        item["matched"]
        for item in results
    )

    return {
        "concept_id": concept_id,
        "concept": concept["concept"],
        "timestamp": concept["timestamp"],
        "matched_requirements": matched_count,
        "total_requirements": len(results),
        "requirements": results,
    }


def main():
    summary = json.loads(
        SUMMARY_PATH.read_text(
            encoding="utf-8"
        )
    )

    reference = json.loads(
        REFERENCE_PATH.read_text(
            encoding="utf-8"
        )
    )

    concepts = (
        summary.get("explained_concepts", [])
        + summary.get("mentioned_concepts", [])
        + summary.get("uncertain_concepts", [])
    )

    print("\nEXPLANATION COMPLETENESS EVALUATION")
    print("=" * 60)

    evaluated = []

    for entry in reference["reviewed_concepts"]:
        concept_id = entry["concept_id"]

        matches = [
            concept
            for concept in concepts
            if matches_reference_concept(
                concept,
                concept_id,
            )
]

        # Use timestamp to disambiguate repeated topics.
        matches = [
            concept
            for concept in matches
            if concept["timestamp"]
            == entry["timestamp"]
        ]

        if not matches:
            print(
                f"\nNOT FOUND: {concept_id} "
                f"at {entry['timestamp']}"
            )
            continue

        result = evaluate_concept(
            matches[0],
            entry,
        )

        evaluated.append(result)

        print(
            f"\n[{result['timestamp']}] "
            f"{result['concept']}"
        )

        print(
            f"Matched requirements: "
            f"{result['matched_requirements']}/"
            f"{result['total_requirements']}"
        )

        for item in result["requirements"]:
            status = (
                "PASS"
                if item["matched"]
                else "MISSING"
            )

            print(
                f"  [{status}] "
                f"{item['requirement']}"
            )

    print("\nSUMMARY")
    print("-" * 60)

    total_matched = sum(
        item["matched_requirements"]
        for item in evaluated
    )

    total_required = sum(
        item["total_requirements"]
        for item in evaluated
    )

    print(
        f"Reviewed concepts evaluated: "
        f"{len(evaluated)}/"
        f"{len(reference['reviewed_concepts'])}"
    )

    print(
        f"Requirements matched: "
        f"{total_matched}/{total_required}"
    )

    if total_required:
        print(
            f"Keyword coverage: "
            f"{100 * total_matched / total_required:.1f}%"
        )

    print(
        "\nNote: Keyword coverage is not "
        "a semantic accuracy score."
    )


if __name__ == "__main__":
    main()
