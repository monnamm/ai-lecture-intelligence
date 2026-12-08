
from pydantic import ValidationError
from schemas import LectureSummary


valid_output = {
    "lecture_summary": "מבוא לאוטומטים סופיים",
    "key_concepts": [
        {
            "concept": "אוטומט סופי",
            "explanation": "מודל חישובי עם מספר סופי של מצבים.",
            "timestamp": "00:00:25"
        }
    ]
}

invalid_output = {
    "lecture_summary": "מבוא לאוטומטים סופיים",
    "key_concepts": [
        {
            "concept": "אוטומט סופי",
            "timestamp": "00:00:25"
        }
    ]
}

# Positive test
summary = LectureSummary.model_validate(valid_output)
print("Valid summary accepted:", summary.lecture_summary)

# Negative test
try:
    LectureSummary.model_validate(invalid_output)
except ValidationError:
    print("TEST PASSED: Missing explanation rejected.")
else:
    raise AssertionError("Invalid summary was accepted.")
