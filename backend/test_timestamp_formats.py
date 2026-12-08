
from lecture_summariser import (
    normalise_timestamp,
    validate_summary_timestamps,
)

assert normalise_timestamp("0:25") == "00:00:25"
assert normalise_timestamp("12:35") == "00:12:35"
assert normalise_timestamp("1:00:05") == "01:00:05"

transcript = """
[0:25] הגדרה של אוטומט סופי.
[12:35] הסבר על פונקציית המעברים.
[1:00:05] דוגמה למצב מקבל.
"""

summary = {
    "key_concepts": [
        {"timestamp": "00:00:25"},
        {"timestamp": "00:12:35"},
        {"timestamp": "01:00:05"},
    ]
}

result = validate_summary_timestamps(summary, transcript)

assert result["valid"] is True
assert result["checked_concepts"] == 3

print("TEST PASSED: Panopto timestamp formats supported.")
