import unittest
from copy import deepcopy

from lecture_merger import merge_chunk_summaries

from lecture_merger_experimental import (
    merge_chunk_summaries_conservative,
)


DOMAIN_CASES = [
    (
        "computability",
        "דלתא סטאר",
        "פונקציית מעבר המוגדרת על מילים.",
        "הגדרה רקורסיבית של דלתא סטאר",
        "הפונקציה מוגדרת באמצעות רקורסיה.",
    ),
    (
        "machine_learning",
        "Gradient descent",
        "An iterative optimisation algorithm.",
        "Gradient descent update rule",
        "Parameters are updated using the gradient.",
    ),
    (
        "operating_systems",
        "Deadlock",
        "Processes wait indefinitely for resources.",
        "Deadlock prevention",
        "Prevent at least one necessary condition.",
    ),
    (
        "psychology",
        "Classical conditioning",
        "Learning through stimulus association.",
        "Extinction in classical conditioning",
        "The conditioned response weakens.",
    ),
    (
        "economics",
        "Inflation",
        "A sustained increase in the price level.",
        "Inflation measurement",
        "Price indices measure changes in prices.",
    ),
    (
        "computational_biology",
        "Sequence alignment",
        "Correspondence between biological sequences.",
        "Sequence alignment scoring",
        "Matches and gaps receive numerical scores.",
    ),
]


def concept(name, explanation, timestamp):
    return {
        "concept": name,
        "explanation": explanation,
        "timestamp": timestamp,
    }


def chunks(*records):
    return [
        {
            "chunk_id": index,
            "key_concepts": [record],
        }
        for index, record in enumerate(records, 1)
    ]


class TestConservativeMerger(unittest.TestCase):

    def merge(self, records, window=300):
        return merge_chunk_summaries_conservative(
            records,
            merge_window_seconds=window,
        )

    def test_exact_duplicates_across_domains(self):
        for domain, name, explanation, _, _ in DOMAIN_CASES:
            with self.subTest(domain=domain):
                records = chunks(
                    concept(name, explanation, "00:01:00"),
                    concept(name, explanation, "00:02:00"),
                )

                result = self.merge(records)

                self.assertEqual(result["concept_count"], 1)
                self.assertEqual(
                    result["key_concepts"][0]["timestamp"],
                    "00:01:00",
                )

    def test_related_concepts_across_domains(self):
        for domain, name, explanation, related, detail in DOMAIN_CASES:
            with self.subTest(domain=domain):
                records = chunks(
                    concept(name, explanation, "00:01:00"),
                    concept(related, detail, "00:02:00"),
                )

                self.assertEqual(
                    self.merge(records)["concept_count"],
                    2,
                )

    def test_additional_information_across_domains(self):
        for domain, name, explanation, _, detail in DOMAIN_CASES:
            with self.subTest(domain=domain):
                records = chunks(
                    concept(name, explanation, "00:01:00"),
                    concept(
                        name,
                        explanation + " " + detail,
                        "00:02:00",
                    ),
                )

                self.assertEqual(
                    self.merge(records)["concept_count"],
                    2,
                )

    def test_recursive_definition_and_theorem_preserved(self):
        records = chunks(
            concept(
                "דלתא סטאר",
                "Extended transition function.",
                "00:03:51",
            ),
            concept(
                "הגדרה רקורסיבית של דלתא סטאר",
                "Recursive definition.",
                "00:05:33",
            ),
            concept(
                "טענת השרשור עבור דלתא סטאר",
                "Concatenation theorem.",
                "00:07:06",
            ),
        )

        self.assertEqual(
            merge_chunk_summaries(records)["concept_count"],
            1,
        )

        self.assertEqual(
            self.merge(records)["concept_count"],
            3,
        )

    def test_transitive_suppression_prevented(self):
        records = chunks(
            concept("Topic", "Explanation.", "00:00:00"),
            concept("Topic", "Explanation.", "00:04:00"),
            concept("Topic", "Explanation.", "00:08:00"),
        )

        self.assertEqual(
            merge_chunk_summaries(records)["concept_count"],
            1,
        )

        result = self.merge(records)

        self.assertEqual(result["concept_count"], 2)

        self.assertEqual(
            [
                item["timestamp"]
                for item in result["key_concepts"]
            ],
            ["00:00:00", "00:08:00"],
        )

    def test_inside_merge_window(self):
        records = chunks(
            concept("Topic", "Explanation.", "00:00:00"),
            concept("Topic", "Explanation.", "00:04:59"),
        )

        self.assertEqual(self.merge(records)["concept_count"], 1)

    def test_exact_merge_window_boundary(self):
        records = chunks(
            concept("Topic", "Explanation.", "00:00:00"),
            concept("Topic", "Explanation.", "00:05:00"),
        )

        self.assertEqual(self.merge(records)["concept_count"], 1)

    def test_outside_merge_window(self):
        records = chunks(
            concept("Topic", "Explanation.", "00:00:00"),
            concept("Topic", "Explanation.", "00:05:01"),
        )

        self.assertEqual(self.merge(records)["concept_count"], 2)

    def test_mathematical_inequality_preserved(self):
        records = chunks(
            concept("Condition", "x < 5", "00:01:00"),
            concept("Condition", "x > 5", "00:02:00"),
        )

        self.assertEqual(self.merge(records)["concept_count"], 2)

    def test_mathematical_sign_preserved(self):
        records = chunks(
            concept("Update rule", "x = x + 1", "00:01:00"),
            concept("Update rule", "x = x - 1", "00:02:00"),
        )

        self.assertEqual(self.merge(records)["concept_count"], 2)

    def test_negation_preserved(self):
        records = chunks(
            concept("Property", "The function is continuous.", "00:01:00"),
            concept("Property", "The function is not continuous.", "00:02:00"),
        )

        self.assertEqual(self.merge(records)["concept_count"], 2)

    def test_whitespace_normalisation(self):
        records = chunks(
            concept("Topic", "An explanation.", "00:01:00"),
            concept("Topic", "An   explanation.", "00:02:00"),
        )

        self.assertEqual(self.merge(records)["concept_count"], 1)

    def test_name_case_normalisation(self):
        records = chunks(
            concept("Gradient Descent", "Explanation.", "00:01:00"),
            concept("gradient descent", "Explanation.", "00:02:00"),
        )

        self.assertEqual(self.merge(records)["concept_count"], 1)

    def test_chronological_order(self):
        records = chunks(
            concept("Second", "Second explanation.", "00:02:00"),
            concept("First", "First explanation.", "00:01:00"),
        )

        result = self.merge(records)

        self.assertEqual(
            [
                item["concept"]
                for item in result["key_concepts"]
            ],
            ["First", "Second"],
        )

    def test_input_not_modified(self):
        records = chunks(
            concept("Topic", "Explanation.", "00:01:00"),
            concept("Topic", "Explanation.", "00:02:00"),
        )

        original = deepcopy(records)

        self.merge(records)

        self.assertEqual(records, original)

    def test_source_provenance_preserved(self):
        records = chunks(
            concept("Topic", "Explanation.", "00:01:00"),
        )

        result = self.merge(records)

        self.assertEqual(
            result["key_concepts"][0]["source_chunk"],
            1,
        )

    def test_empty_input(self):
        self.assertEqual(
            self.merge([]),
            {
                "chunk_count": 0,
                "concept_count": 0,
                "key_concepts": [],
            },
        )

    def test_invalid_merge_windows(self):
        for window in (-1, True, 1.5, "300", None):
            with self.subTest(window=window):
                with self.assertRaises(ValueError):
                    self.merge([], window)


if __name__ == "__main__":
    unittest.main()
