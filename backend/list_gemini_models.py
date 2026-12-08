
import os
from pathlib import Path

from dotenv import load_dotenv
from google import genai

load_dotenv(Path(__file__).resolve().parent / ".env")

api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise RuntimeError("GEMINI_API_KEY is missing")

client = genai.Client(api_key=api_key)

print("Available Gemini models:\n")

for model in client.models.list():
    name = model.name or ""

    if "gemini" in name.lower() and "flash" in name.lower():
        print(name)
