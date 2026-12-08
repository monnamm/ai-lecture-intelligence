
from evaluation.concept_matcher import match_concept
from evaluation.concept_judge import judge_concept


def resolve_concept(phrase: str) -> dict:
    """
    Resolve a Hebrew concept phrase to a known concept ID.

    First attempt deterministic alias matching.
    If no alias matches, ask Gemini to assess equivalence.
    """

    alias_match = match_concept(phrase)

    if alias_match is not None:
        return {
            "concept_id": alias_match,
            "method": "alias",
        }

    concept_id = judge_concept(phrase)

    return {
        "concept_id": concept_id,
        "method": "gemini",
    }
