import unittest

from lecture_merger_experimental import (
    merge_chunk_summaries_conservative,
)

from evaluation.test_conservative_merger import (
    concept,
    chunks,
)


DISTINCT_NAMES = [
    ("x < 5", "x > 5"),
    ("x ≤ 5", "x ≥ 5"),
    ("δ", "δ*"),
    ("O(n²)", "O(n2)"),
    ("O(n)", "o(n)"),
    ("x + y", "x - y"),
    ("P(A)", "P(A')"),
    ("A ∩ B", "A ∪ B"),
    ("x", "X"),
    ("L1", "L2"),
    ("p → q", "p ↔ q"),
    ("H₀", "H₁"),
    ("μ", "σ"),
    ("a", "A"),
]


class TestMathematicalIdentity(unittest.TestCase):

    def test_distinct_mathematical_names(self):
        for first, second in DISTINCT_NAMES:
            with self.subTest(
                first=first,
                second=second,
            ):
                records = chunks(
                    concept(
                        first,
                        "Mathematical concept.",
                        "00:01:00",
                    ),
                    concept(
                        second,
                        "Mathematical concept.",
                        "00:02:00",
                    ),
                )

                result = (
                    merge_chunk_summaries_conservative(
                        records
                    )
                )

                self.assertEqual(
                    result["concept_count"],
                    2,
                )

    def test_identical_mathematical_names(self):
        for first, _ in DISTINCT_NAMES:
            with self.subTest(name=first):
                records = chunks(
                    concept(
                        first,
                        "Mathematical concept.",
                        "00:01:00",
                    ),
                    concept(
                        first,
                        "Mathematical concept.",
                        "00:02:00",
                    ),
                )

                result = (
                    merge_chunk_summaries_conservative(
                        records
                    )
                )

                self.assertEqual(
                    result["concept_count"],
                    1,
                )

    def test_canonical_unicode_equivalence(self):
        records = chunks(
            concept(
                "Café",
                "Explanation.",
                "00:01:00",
            ),
            concept(
                "Cafe\u0301",
                "Explanation.",
                "00:02:00",
            ),
        )

        result = merge_chunk_summaries_conservative(
            records
        )

        self.assertEqual(result["concept_count"], 1)

    def test_name_whitespace_equivalence(self):
        records = chunks(
            concept(
                "Gradient descent",
                "Explanation.",
                "00:01:00",
            ),
            concept(
                "Gradient   descent",
                "Explanation.",
                "00:02:00",
            ),
        )

        result = merge_chunk_summaries_conservative(
            records
        )

        self.assertEqual(result["concept_count"], 1)


if __name__ == "__main__":
    unittest.main()
