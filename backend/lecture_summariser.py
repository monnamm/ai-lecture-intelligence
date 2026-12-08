
import os
import json
import re
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai.errors import ServerError

from schemas import LectureSummary


class AIServiceUnavailableError(Exception):
    """Raised when the AI provider is temporarily unavailable."""
    pass


load_dotenv(
    Path(__file__).resolve().parent / ".env"
)


# ============================================================
# TIMESTAMP NORMALISATION
# ============================================================

def normalise_timestamp(timestamp: str) -> str:
    if not isinstance(timestamp, str):
        raise ValueError(
            f"Invalid timestamp: {timestamp}"
        )

    parts = timestamp.split(":")

    if len(parts) == 2:
        minutes, seconds = map(int, parts)
        hours = 0

    elif len(parts) == 3:
        hours, minutes, seconds = map(int, parts)

    else:
        raise ValueError(
            f"Invalid timestamp: {timestamp}"
        )

    if hours < 0 or minutes < 0 or seconds < 0:
        raise ValueError(
            f"Invalid timestamp: {timestamp}"
        )

    if seconds >= 60:
        raise ValueError(
            f"Invalid timestamp: {timestamp}"
        )

    if len(parts) == 3 and minutes >= 60:
        raise ValueError(
            f"Invalid timestamp: {timestamp}"
        )

    return (
        f"{hours:02d}:"
        f"{minutes:02d}:"
        f"{seconds:02d}"
    )


def extract_valid_timestamps(
    transcript: str,
) -> list[str]:
    raw_timestamps = re.findall(
        r"^\[(\d+(?::\d{1,2}){1,2})\]",
        transcript,
        re.MULTILINE,
    )

    return sorted({
        normalise_timestamp(timestamp)
        for timestamp in raw_timestamps
    })


def validate_summary_timestamps(
    summary: dict,
    transcript: str,
) -> dict:
    valid_timestamps = set(
        extract_valid_timestamps(transcript)
    )

    invalid_timestamps = []

    concepts = summary.get(
        "key_concepts",
        [],
    )

    for concept in concepts:
        timestamp = concept.get(
            "timestamp"
        )

        try:
            normalised = normalise_timestamp(
                timestamp
            )

        except (
            ValueError,
            TypeError,
            AttributeError,
        ):
            invalid_timestamps.append(
                timestamp
            )
            continue

        if normalised not in valid_timestamps:
            invalid_timestamps.append(
                timestamp
            )

    return {
        "valid": len(invalid_timestamps) == 0,
        "checked_concepts": len(concepts),
        "invalid_timestamps": invalid_timestamps,
    }


# ============================================================
# IMPROVED ACADEMIC SUMMARISATION PROMPT
# ============================================================

def build_summary_prompt(transcript: str) -> str:
    return f"""
You are an academic lecture assistant creating reliable
study notes from a Hebrew university lecture transcript.

Your goal is to help a student understand and revise the
material without needing to reread the entire transcript.

The transcript may contain automatic speech recognition
errors, incomplete sentences, and incorrectly transcribed
mathematical notation.

GENERAL RULES:
1. Write the lecture summary, concept names, and all
   explanations in clear, academically appropriate Hebrew.
2. Use only information supported by the transcript.
3. Do not invent definitions, examples, mathematical
   conditions, proofs, or timestamps.
4. If the transcript is ambiguous or incomplete, explain
   only what can be established reliably.
5. Identify the main topic and summarise what was taught.
6. Extract up to three important concepts from this chunk.
7. Prioritise concepts that the lecturer defines, explains,
   demonstrates, or develops in detail.
8. Do not treat a brief mention as a full explanation.

EXPLANATION QUALITY REQUIREMENTS:
For each extracted concept:

1. Provide a self-contained explanation that a student
   can understand without reading the previous concept.

2. Include the essential definition and its conditions
   whenever the lecturer provides them.

3. Explain how or why the concept works when this is
   discussed in the transcript.

4. Preserve important distinctions between related
   concepts, especially when the lecturer explicitly
   compares them.

5. For mathematical and computer science concepts,
   preserve the meaning of relevant symbols, variables,
   states, and logical conditions.

6. If the lecturer presents a concrete example, include
   its relevant details when needed for understanding.

7. Prefer two to four informative Hebrew sentences when
   sufficient information is available. Do not add filler
   merely to make an explanation longer.

8. Avoid circular explanations. Do not define a concept
   merely by repeating its name.

9. Avoid vague statements such as "the lecturer explains
   the concept" or "this is an important definition".
   Explain the actual concept instead.

10. Never fill gaps using general subject knowledge
    unless the transcript itself supports that information.

CONCEPT SELECTION:
- Select at most three important concepts.
- Prefer substantial teaching over passing references.
- Keep closely related concepts separate when they have
  distinct definitions or conditions.
- Avoid repeating the same concept under different names
  within the same chunk.

TIMESTAMP RULES:
1. Every concept must have a timestamp copied EXACTLY
   from a timestamp appearing in square brackets in
   the transcript.
2. Select a timestamp where the concept is actually
   discussed or defined.
3. Do not estimate or interpolate timestamps.
4. Do not invent timestamps.
5. If no supporting timestamp exists, omit the concept.

OUTPUT FORMAT:
Return valid JSON only, using exactly this structure:

{{
    "lecture_summary": "...",
    "key_concepts": [
        {{
            "concept": "...",
            "explanation": "...",
            "timestamp": "HH:MM:SS"
        }}
    ]
}}

Do not include additional JSON fields.
Do not include Markdown formatting outside the JSON.

TRANSCRIPT:
{transcript}
"""


# ============================================================
# TIMESTAMP CORRECTION PROMPT
# ============================================================

def build_timestamp_correction_prompt(
    transcript: str,
    summary: dict,
    invalid_timestamps: list,
) -> str:
    allowed_timestamps = extract_valid_timestamps(
        transcript
    )

    return f"""
You are correcting timestamp references in an academic
lecture summary.

The previous summary contains timestamps that do not
exist in the original transcript.

INVALID TIMESTAMPS:
{json.dumps(invalid_timestamps, ensure_ascii=False)}

ALLOWED TIMESTAMPS:
{json.dumps(allowed_timestamps, ensure_ascii=False)}

ORIGINAL SUMMARY:
{json.dumps(summary, ensure_ascii=False, indent=2)}

ORIGINAL TRANSCRIPT:
{transcript}

INSTRUCTIONS:
1. Keep the lecture summary and concept explanations unchanged.
2. Correct only invalid concept timestamps.
3. Every corrected timestamp MUST appear in ALLOWED TIMESTAMPS.
4. Choose a timestamp where the concept is actually discussed.
5. Do not simply choose the nearest timestamp.
6. If a concept cannot be supported by a suitable timestamp,
   remove that concept from key_concepts.
7. Do not invent timestamps or concepts.
8. Return the complete corrected summary as valid JSON.
9. Preserve the original JSON structure.
"""


# ============================================================
# GEMINI REQUEST HANDLING
# ============================================================

def generate_json_response(
    client,
    model: str,
    prompt: str,
    request_name: str,
) -> dict:
    max_retries = 3

    for attempt in range(max_retries):
        try:
            print(
                f"Sending {request_name} request "
                f"(attempt {attempt + 1}/{max_retries})...",
                flush=True,
            )

            response = client.models.generate_content(
                model=model,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                },
            )

            if not response.text:
                raise RuntimeError(
                    "Gemini returned an empty response"
                )

            return json.loads(
                response.text
            )

        except ServerError as error:
            if error.code != 503:
                raise

            if attempt == max_retries - 1:
                raise AIServiceUnavailableError(
                    "Gemini is temporarily overloaded. "
                    "Please try again later."
                ) from error

            delay = 2 ** (attempt + 1)

            print(
                f"Gemini is busy. "
                f"Retrying in {delay} seconds...",
                flush=True,
            )

            time.sleep(delay)


# ============================================================
# LECTURE SUMMARISATION PIPELINE
# ============================================================

def summarise_lecture(transcript: str) -> dict:
    api_key = os.getenv(
        "GEMINI_API_KEY"
    )

    if not api_key:
        raise RuntimeError(
            "GEMINI_API_KEY is missing"
        )

    client = genai.Client(
        api_key=api_key
    )

    model = os.getenv(
        "GEMINI_MODEL",
        "gemini-3.8-flash",
    )

    # Step 1: Generate the initial summary.
    raw_summary = generate_json_response(
        client=client,
        model=model,
        prompt=build_summary_prompt(
            transcript
        ),
        request_name="summarisation",
    )

    summary = LectureSummary.model_validate(
        raw_summary
    ).model_dump()

    # Step 2: Validate its timestamps.
    validation = validate_summary_timestamps(
        summary,
        transcript,
    )

    if validation["valid"]:
        return summary

    print(
        "\nInvalid timestamps detected: "
        f"{validation['invalid_timestamps']}",
        flush=True,
    )

    print(
        "Requesting timestamp correction...",
        flush=True,
    )

    # Step 3: Ask Gemini to correct invalid references.
    corrected_raw = generate_json_response(
        client=client,
        model=model,
        prompt=build_timestamp_correction_prompt(
            transcript,
            summary,
            validation["invalid_timestamps"],
        ),
        request_name="timestamp correction",
    )

    corrected_summary = LectureSummary.model_validate(
        corrected_raw
    ).model_dump()

    # Step 4: Validate corrected timestamps.
    corrected_validation = validate_summary_timestamps(
        corrected_summary,
        transcript,
    )

    if not corrected_validation["valid"]:
        raise ValueError(
            "Gemini timestamp correction failed. "
            "Invalid timestamps remain: "
            f"{corrected_validation['invalid_timestamps']}"
        )

    # Ensure correction did not introduce new concepts
    # or change the lecture summary.
    if (
        corrected_summary["lecture_summary"]
        != summary["lecture_summary"]
    ):
        raise ValueError(
            "Timestamp correction unexpectedly "
            "changed the lecture summary."
        )

    original_concepts = summary[
        "key_concepts"
    ]

    corrected_concepts = corrected_summary[
        "key_concepts"
    ]

    original_pairs = [
        (
            item["concept"],
            item["explanation"],
        )
        for item in original_concepts
    ]

    corrected_pairs = [
        (
            item["concept"],
            item["explanation"],
        )
        for item in corrected_concepts
    ]

    # Correction may remove unsupported concepts,
    # but must not rewrite or add concepts.
    remaining = iter(
        original_pairs
    )

    for corrected_pair in corrected_pairs:
        for original_pair in remaining:
            if original_pair == corrected_pair:
                break
        else:
            raise ValueError(
                "Timestamp correction unexpectedly "
                "changed or added a concept."
            )

    print(
        "Timestamp correction successful.",
        flush=True,
    )

    return corrected_summary


# ============================================================
# LOCAL TEST
# ============================================================

if __name__ == "__main__":
    sample_transcript = """
[00:00:10] היום נלמד על אוטומטים סופיים.
[00:00:25] אוטומט סופי הוא מודל חישובי עם מספר סופי של מצבים.
[00:00:45] המעבר בין המצבים תלוי בקלט ובפונקציית המעברים.
[00:01:10] מצב מקבל קובע האם המילה שייכת לשפה.
"""

    result = summarise_lecture(
        sample_transcript
    )

    print(
        "\nGenerated lecture summary:\n"
    )

    print(
        json.dumps(
            result,
            ensure_ascii=False,
            indent=2,
        )
    )

    validation = validate_summary_timestamps(
        result,
        sample_transcript,
    )

    print(
        "\nTimestamp validation:\n"
    )

    print(
        json.dumps(
            validation,
            ensure_ascii=False,
            indent=2,
        )
    )
