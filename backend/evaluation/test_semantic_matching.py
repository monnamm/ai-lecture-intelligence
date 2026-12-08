
from concept_matcher import match_concept


test_cases = {
    "אוטומט סופי": "finite_automaton",
    "אוטומט סופי!": "finite_automaton",
    "  פונקציית מעברים  ": "state_transition",
    "פונקציית המעברים": "state_transition",
    "מצבים מקבלים": "accepting_state",
    "מושג לא מוכר": None,
}

for phrase, expected in test_cases.items():
    actual = match_concept(phrase)

    assert actual == expected, (
        f"Failed for {phrase}: expected {expected}, got {actual}"
    )

    print(f"{phrase!r} -> {actual}")

print("\nTEST PASSED: Hebrew concept matching works.")
