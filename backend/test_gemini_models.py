
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai

load_dotenv(Path(__file__).resolve().parent / ".env")

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise RuntimeError("GEMINI_API_KEY is missing")

client = genai.Client(api_key=api_key)

models = [
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite",
]

prompt = (
    "Explain in Hebrew, in one short sentence, "
    "what a finite automaton is."
)

for model in models:
    print(f"\nTesting {model}...", flush=True)

    start = time.monotonic()

    try:
        response = client.models.generate_content(
            model=model,
            contents=prompt,
        )

        elapsed = time.monotonic() - start

        print(f"SUCCESS ({elapsed:.1f} seconds)")
        print(response.text)

    except Exception as error:
        elapsed = time.monotonic() - start

        print(f"FAILED ({elapsed:.1f} seconds)")
        print(f"{type(error).__name__}: {error}")
