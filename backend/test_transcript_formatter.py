
from transcript_formatter import format_transcript_for_ai

sample_record = {
    "id": "test-lecture",
    "lecture_title": "Introduction to Automata",
    "segments": [
        {
            "timestamp": "00:00:15",
            "start_seconds": 15,
            "text": "שלום לכולם"
        },
        {
            "timestamp": "00:00:25",
            "start_seconds": 25,
            "text": "היום נלמד על אוטומטים סופיים"
        },
        {
            "timestamp": "00:00:45",
            "start_seconds": 45,
            "text": "אוטומט סופי הוא מודל חישובי"
        }
    ]
}

formatted = format_transcript_for_ai(sample_record)

print("Formatted transcript:\n")
print(formatted)

assert formatted == (
    "[00:00:15] שלום לכולם\n"
    "[00:00:25] היום נלמד על אוטומטים סופיים\n"
    "[00:00:45] אוטומט סופי הוא מודל חישובי"
)

print("\nTEST PASSED: Transcript formatted correctly.")
