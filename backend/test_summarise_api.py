
from unittest.mock import patch
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)

# Simulated Gemini response
fake_summary = {
    "lecture_summary": "מבוא לאוטומטים סופיים",
    "key_concepts": [
        {
            "concept": "אוטומט סופי",
            "explanation": "מודל חישובי עם מספר סופי של מצבים.",
            "timestamp": "00:00:25"
        }
    ]
}

# Create a test transcript through our API.
transcript_data = {
    "lecture_title": "Test Lecture",
    "language": "he",
    "transcript": (
        "[00:00:10] היום נלמד על אוטומטים סופיים.\n"
        "[00:00:25] אוטומט סופי הוא מודל חישובי."
    )
}

response = client.post("/transcripts", json=transcript_data)

assert response.status_code == 200, response.text

transcript_id = response.json()["transcript_id"]

# Replace Gemini with a simulated response during this request.
with patch("main.summarise_lecture", return_value=fake_summary) as mock_ai:
    response = client.post(
        f"/transcripts/{transcript_id}/summarise"
    )

    mock_ai.assert_called_once()

assert response.status_code == 200, response.text

result = response.json()

assert result["transcript_id"] == transcript_id
assert result["summary"] == fake_summary

print("TEST PASSED: FastAPI summarisation endpoint works.")
print("Gemini API calls made: 0")
