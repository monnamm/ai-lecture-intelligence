
from lecture_summariser import validate_summary_timestamps

sample_transcript = """
[00:00:10] היום נלמד על אוטומטים סופיים.
[00:00:25] אוטומט סופי הוא מודל חישובי עם מספר סופי של מצבים.
[00:00:45] המעבר בין המצבים תלוי בקלט ובפונקציית המעברים.
[00:01:10] מצב מקבל קובע האם המילה שייכת לשפה.
"""

# Simulated AI output containing a fabricated timestamp
fake_summary = {
    "lecture_summary": "מבוא לאוטומטים סופיים",
    "key_concepts": [
        {
            "concept": "אוטומט סופי",
            "explanation": "מודל חישובי עם מספר סופי של מצבים.",
            "timestamp": "00:00:25"
        },
        {
            "concept": "מצב מקבל",
            "explanation": "מצב הקובע האם מילה שייכת לשפה.",
            "timestamp": "00:09:99"
        }
    ]
}

result = validate_summary_timestamps(fake_summary, sample_transcript)

print("Validation result:", result)

assert result["valid"] is False
assert result["checked_concepts"] == 2
assert result["invalid_timestamps"] == ["00:09:99"]

print("TEST PASSED: Fabricated timestamp detected.")
