
from timestamp_validator import validate_summary_timestamps


segments = [
    {"timestamp": "00:01:00", "text": "אוטומט סופי"},
    {"timestamp": "00:02:00", "text": "פונקציית מעברים"},
    {"timestamp": "00:03:00", "text": "מצב מקבל"},
]

summary = {
    "key_concepts": [
        {
            "concept": "אוטומט סופי",
            "timestamp": "00:01:00",
        },
        {
            "concept": "מצב מקבל",
            "timestamp": "00:04:15",
        },
    ]
}

report = validate_summary_timestamps(summary, segments)

print("\nTIMESTAMP VALIDATION REPORT")
print("-" * 50)

for result in report["results"]:
    print(result)

print(f"\nValid: {report['valid_count']}/{report['total']}")

assert report["all_valid"] is False
assert report["valid_count"] == 1
assert report["total"] == 2

print("\nTEST PASSED")
