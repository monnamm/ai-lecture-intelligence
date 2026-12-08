
import os
from pathlib import Path
import time
from google.genai.errors import ServerError
from dotenv import load_dotenv
from google import genai

# Load environment variables from backend/.env
load_dotenv(Path(__file__).resolve().parent / ".env")

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise RuntimeError("GEMINI_API_KEY is missing from .env")

# Create an authenticated Gemini client
client = genai.Client(api_key=api_key)

# Send a small test request
for attempt in range(3):
    try:
        print(f"Sending request (attempt {attempt + 1}/3)...")

        response = client.models.generate_content(
            model=os.getenv("GEMINI_MODEL", "gemini-3.8-flash"),
            contents=(
                "Explain in Hebrew, in two short sentences, "
                "what a finite automaton is."
            ),
        )

        print("\nGemini response:\n")
        print(response.text)
        break

    except ServerError as error:
        if error.code != 503:
            raise

        if attempt == 2:
            print("Gemini is temporarily unavailable. Try again later.")
            raise

        delay = 2 ** (attempt + 1)
        print(f"Server busy. Retrying in {delay} seconds...")
        time.sleep(delay)
