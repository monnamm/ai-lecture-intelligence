
from unittest.mock import patch
from fastapi.testclient import TestClient

from main import app
from lecture_summariser import AIServiceUnavailableError

client = TestClient(app)

transcript_data = {
    "lecture_title": "Service Unavailable Test",
    "language": "he",
    "transcript": "[00:00:10] בדיקת שירות AI."
}

create_response = client.post(
    "/transcripts",
    json=transcript_data
)

assert create_response.status_code == 200
transcript_id = create_response.json()["transcript_id"]

with patch(
    "main.summarise_lecture",
    side_effect=AIServiceUnavailableError("Gemini overloaded")
):
    response = client.post(
        f"/transcripts/{transcript_id}/summarise"
    )

assert response.status_code == 503, response.text
assert response.headers["retry-after"] == "60"

print("TEST PASSED: AI outage returns HTTP 503.")
print("Gemini API calls made: 0")
