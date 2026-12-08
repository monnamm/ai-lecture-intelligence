
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from pydantic import BaseModel


BACKEND_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BACKEND_DIR / ".env")

MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")


class ConceptJudgement(BaseModel):
    concept_id: str | None


CONCEPT_DEFINITIONS = """
finite_automaton:
מודל חישובי בעל מספר סופי של מצבים, המשמש לזיהוי שפות.

state_transition:
הכלל הקובע את המעבר בין מצבים בהתאם למצב הנוכחי ולקלט.

accepting_state:
מצב שמציין שמילת הקלט מתקבלת על ידי האוטומט.
"""


def judge_concept(phrase: str) -> str | None:
    client = genai.Client()

    prompt = f"""
You are evaluating Hebrew terminology in automata theory.

Determine whether the phrase refers to exactly one of the
three concepts defined below.

{CONCEPT_DEFINITIONS}

Rules:
1. Match conceptual meaning, not merely similar vocabulary.
2. Related concepts are not necessarily equivalent.
3. Return null if the phrase describes another concept.
4. Do not force a match.
5. Return only one concept_id or null.

Phrase:
{phrase}
"""

    response = client.models.generate_content(
        model=MODEL_NAME,
        contents=prompt,
        config={
            "response_mime_type": "application/json",
            "response_schema": ConceptJudgement,
            "temperature": 0,
        },
    )

    if not response.text:
        raise ValueError("Gemini returned an empty response")

    result = ConceptJudgement.model_validate_json(
        response.text
    )

    valid_ids = {
        "finite_automaton",
        "state_transition",
        "accepting_state",
    }

    if result.concept_id not in valid_ids | {None}:
        raise ValueError(
            f"Unexpected concept: {result.concept_id}"
        )

    return result.concept_id
