
import json
import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai.errors import ClientError, ServerError

load_dotenv()

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"]
)

MODEL = os.getenv(
    "GEMINI_MODEL",
    "gemini-3.5-flash-lite",
)


def classify_concept_depth(concept, transcript, max_retries=3):
    """
    Classify whether a concept was explained,
    merely mentioned, or cannot be determined.

    Returns a dictionary containing:
      concept
      timestamp
      classification
      reasoning
      evidence_timestamp
    """

    prompt = f"""
You are evaluating an educational lecture transcript.

The transcript may be in Hebrew and may contain
automatic speech recognition errors.

Your task is to classify ONE concept.

Concept: {concept['concept']}
Original timestamp: {concept['timestamp']}

Classification rules:

1. "explained":
The lecturer meaningfully teaches, defines, proves,
demonstrates, or works through the concept.

2. "mentioned":
The lecturer only references the concept, lists it,
or announces that it will be discussed later.

3. "uncertain":
There is insufficient evidence to decide.

Important:
- Judge only the supplied transcript.
- Do not use outside knowledge.
- Do not assume a topic was taught because it is familiar.
- A short but meaningful definition counts as explained.
- The evidence timestamp must appear exactly in the transcript.
- If there is no suitable evidence, use null.
- Do not invent evidence.
- Return only valid JSON.

Required JSON format:

{{
  "classification": "explained",
  "reasoning": "Brief justification",
  "evidence_timestamp": "00:00:00"
}}

TRANSCRIPT:

{transcript}
"""

    for attempt in range(max_retries):
        try:
            response = client.models.generate_content(
                model=MODEL,
                contents=prompt,
                config={
                    "response_mime_type": "application/json",
                    "temperature": 0,
                },
            )

            result = json.loads(response.text)

            classification = result.get("classification")

            if classification not in {
                "explained",
                "mentioned",
                "uncertain",
            }:
                raise ValueError(
                    f"Unexpected classification: {classification}"
                )

            valid_timestamps = {
                line.split("]", 1)[0][1:]
                for line in transcript.splitlines()
                if line.startswith("[") and "]" in line
            }

            evidence_timestamp = result.get(
                "evidence_timestamp"
            )

            if evidence_timestamp not in valid_timestamps:
                evidence_timestamp = None

            return {
                "concept": concept["concept"],
                "timestamp": concept["timestamp"],
                "classification": classification,
                "reasoning": result.get("reasoning", ""),
                "evidence_timestamp": evidence_timestamp,
            }


        except Exception as error:
            # Preserve Gemini API errors so the outer pipeline
            # can handle 429 rate limits and 503 overloads.
            if isinstance(error, (ClientError, ServerError)):
                raise

            if attempt == max_retries - 1:
                raise RuntimeError(
                    "Concept depth classification failed"
                ) from error

            wait_seconds = 2 ** (attempt + 1)

            print(
                f"Classification attempt failed. "
                f"Retrying in {wait_seconds} seconds..."
            )

            time.sleep(wait_seconds)


            wait_seconds = 2 ** (attempt + 1)

            print(
                f"Classification attempt failed. "
                f"Retrying in {wait_seconds} seconds..."
            )

            time.sleep(wait_seconds)
