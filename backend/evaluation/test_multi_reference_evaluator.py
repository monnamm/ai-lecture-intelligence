
import unittest

from copy import deepcopy

from evaluation.multi_reference_evaluator import (
    partition_signature,
    validate_references,
    evaluate_against_references,
)


CONCEPTS = {
    f"C{index:03d}": {
        "concept_id": f"C{index:03d}",
        "concept": f"Concept {index}",
        "timestamp": f"00:{index:02d}:00",
        "explanation": f"Explanation of concept {index}.",
    }
    for index in range(1, 7)
}


def make_summary(groups):

    return {
        "sections": [
            {
                "title": f"Section {index}",
                "concepts": [
                    deepcopy(CONCEPTS[concept_id])
                    for concept_id in group
                ],
            }
            for index, group in enumerate(
                groups, start=1
            )
        ]
    }


def make_references():

    return [
        {
            "reference_id": "R001",
            "rationale":
                "Broad academic topic grouping.",
            "summary": make_summary([
                ["C001", "C002", "C003"],
                ["C004", "C005", "C006"],
            ]),
        },
        {
            "reference_id": "R002",
            "rationale":
                "Separate a distinct subtopic.",
            "summary": make_summary([
                ["C001", "C002"],
                ["C003"],
                ["C004", "C005", "C006"],
            ]),
        },
    ]


class TestMultiReferenceEvaluator(unittest.TestCase):

    def setUp(self):

        self.references = make_references()

    # -----------------------------------------
    # Valid predictions
    # -----------------------------------------

    def test_primary_reference_match(self):

        prediction = deepcopy(
            self.references[0]["summary"]
        )

        result = evaluate_against_references(
            prediction,
            self.references,
        )

        self.assertEqual(
            result["primary_reference_f1"], 1.0
        )

        self.assertEqual(
            result["best_reference_f1"], 1.0
        )

        self.assertTrue(
            result["primary_exact_match"]
        )

        self.assertFalse(
            result["alternative_exact_match"]
        )

        self.assertEqual(
            result["outcome"],
            "primary_reference_match",
        )

    def test_alternative_reference_match(self):

        prediction = deepcopy(
            self.references[1]["summary"]
        )

        result = evaluate_against_references(
            prediction,
            self.references,
        )

        self.assertAlmostEqual(
            result["primary_reference_f1"],
            0.8,
        )

        self.assertEqual(
            result["best_reference_f1"], 1.0
        )

        self.assertEqual(
            result["best_reference_id"], "R002"
        )

        self.assertAlmostEqual(
            result["ambiguity_adjustment_pp"],
            20.0,
        )

        self.assertTrue(
            result["alternative_exact_match"]
        )

        self.assertEqual(
            result["outcome"],
            "alternative_reference_match",
        )

    def test_single_reference(self):

        references = self.references[:1]

        prediction = deepcopy(
            references[0]["summary"]
        )

        result = evaluate_against_references(
            prediction,
            references,
        )

        self.assertEqual(
            result["reference_count"], 1
        )

        self.assertEqual(
            result["primary_reference_f1"],
            result["best_reference_f1"],
        )

        self.assertEqual(
            result["ambiguity_adjustment_pp"],
            0.0,
        )

    def test_section_order_independence(self):

        prediction = deepcopy(
            self.references[0]["summary"]
        )

        prediction["sections"].reverse()

        for section in prediction["sections"]:

            section["concepts"].reverse()

            section["title"] = "Renamed topic"

        result = evaluate_against_references(
            prediction,
            self.references,
        )

        self.assertTrue(
            result["primary_exact_match"]
        )

        self.assertEqual(
            result["best_reference_f1"], 1.0
        )

    # -----------------------------------------
    # Incorrect predictions
    # -----------------------------------------

    def test_excessive_merging(self):

        prediction = make_summary([
            list(CONCEPTS),
        ])

        result = evaluate_against_references(
            prediction,
            self.references,
        )

        self.assertAlmostEqual(
            result["primary_reference_f1"],
            12 / 21,
        )

        self.assertFalse(
            result["any_exact_match"]
        )

        self.assertLess(
            result["best_reference_f1"], 1.0
        )

        self.assertGreater(
            result["best_reference_metrics"][
                "false_positive"
            ],
            0,
        )

    def test_excessive_fragmentation(self):

        prediction = make_summary([
            [concept_id]
            for concept_id in CONCEPTS
        ])

        result = evaluate_against_references(
            prediction,
            self.references,
        )

        self.assertEqual(
            result["best_reference_f1"], 0.0
        )

        self.assertFalse(
            result["any_exact_match"]
        )

    def test_incorrect_cross_topic_grouping(self):

        prediction = make_summary([
            ["C001", "C004", "C005"],
            ["C002", "C003", "C006"],
        ])

        result = evaluate_against_references(
            prediction,
            self.references,
        )

        self.assertFalse(
            result["any_exact_match"]
        )

        self.assertLess(
            result["best_reference_f1"], 1.0
        )

        self.assertEqual(
            result["outcome"],
            "no_exact_reference_match",
        )

    # -----------------------------------------
    # Invalid references
    # -----------------------------------------

    def test_empty_reference_list(self):

        with self.assertRaises(ValueError):

            validate_references([])

    def test_duplicate_reference_ids(self):

        self.references[1]["reference_id"] = "R001"

        with self.assertRaises(ValueError):

            validate_references(self.references)

    def test_duplicate_reference_partitions(self):

        duplicate = deepcopy(
            self.references[0]
        )

        duplicate["reference_id"] = "R003"

        duplicate["summary"]["sections"].reverse()

        for section in duplicate["summary"]["sections"]:

            section["title"] = "Different title"

        self.references.append(duplicate)

        with self.assertRaises(ValueError):

            validate_references(self.references)

    def test_missing_reference_rationale(self):

        self.references[0]["rationale"] = ""

        with self.assertRaises(ValueError):

            validate_references(self.references)

    def test_invalid_reference_id(self):

        self.references[0]["reference_id"] = ""

        with self.assertRaises(ValueError):

            validate_references(self.references)

    def test_inconsistent_reference_concepts(self):

        self.references[1]["summary"] = make_summary([
            ["C001", "C002"],
            ["C003"],
            ["C004", "C005"],
        ])

        with self.assertRaises(ValueError):

            validate_references(self.references)

    def test_duplicate_reference_concepts(self):

        self.references[1]["summary"] = make_summary([
            ["C001", "C002", "C003"],
            ["C003", "C004", "C005", "C006"],
        ])

        with self.assertRaises(ValueError):

            validate_references(self.references)

    def test_empty_reference_sections(self):

        self.references[0]["summary"] = {
            "sections": []
        }

        with self.assertRaises(ValueError):

            validate_references(self.references)

    def test_empty_section_in_reference(self):

        self.references[0]["summary"]["sections"].append({
            "title": "Empty section",
            "concepts": [],
        })

        with self.assertRaises(ValueError):

            validate_references(self.references)

    # -----------------------------------------
    # Invalid predictions
    # -----------------------------------------

    def test_missing_prediction_concept(self):

        prediction = make_summary([
            ["C001", "C002", "C003"],
            ["C004", "C005"],
        ])

        with self.assertRaises(ValueError):

            evaluate_against_references(
                prediction,
                self.references,
            )

    def test_unknown_prediction_concept(self):

        prediction = deepcopy(
            self.references[0]["summary"]
        )

        prediction["sections"][0]["concepts"].append({
            "concept_id": "C999",
            "concept": "Unknown concept",
            "timestamp": "00:20:00",
        })

        with self.assertRaises(ValueError):

            evaluate_against_references(
                prediction,
                self.references,
            )

    def test_duplicate_prediction_concept(self):

        prediction = make_summary([
            ["C001", "C002", "C003"],
            ["C003", "C004", "C005", "C006"],
        ])

        with self.assertRaises(ValueError):

            evaluate_against_references(
                prediction,
                self.references,
            )

    def test_empty_prediction(self):

        with self.assertRaises(ValueError):

            evaluate_against_references(
                {"sections": []},
                self.references,
            )

    def test_empty_prediction_section(self):

        prediction = deepcopy(
            self.references[0]["summary"]
        )

        prediction["sections"].append({
            "title": "Empty section",
            "concepts": [],
        })

        with self.assertRaises(ValueError):

            evaluate_against_references(
                prediction,
                self.references,
            )

    # -----------------------------------------
    # Mathematical and integrity edge cases
    # -----------------------------------------

    def test_partition_signature_invariance(self):

        original = self.references[0]["summary"]

        reordered = deepcopy(original)

        reordered["sections"].reverse()

        for section in reordered["sections"]:

            section["concepts"].reverse()

            section["title"] = "Renamed"

        self.assertEqual(
            partition_signature(original),
            partition_signature(reordered),
        )

    def test_distinct_partition_signatures(self):

        self.assertNotEqual(
            partition_signature(
                self.references[0]["summary"]
            ),
            partition_signature(
                self.references[1]["summary"]
            ),
        )

    def test_equal_best_scores_prefer_primary(self):

        prediction = make_summary([
            ["C001", "C004"],
            ["C002", "C005"],
            ["C003", "C006"],
        ])

        result = evaluate_against_references(
            prediction,
            self.references,
        )

        self.assertEqual(
            result["best_reference_f1"], 0.0
        )

        self.assertEqual(
            result["best_reference_id"], "R001"
        )

    def test_all_singleton_exact_reference(self):

        summary = make_summary([
            [concept_id]
            for concept_id in CONCEPTS
        ])

        references = [
            {
                "reference_id": "R001",
                "rationale":
                    "Every concept is independent.",
                "summary": summary,
            }
        ]

        result = evaluate_against_references(
            deepcopy(summary),
            references,
        )

        self.assertTrue(
            result["any_exact_match"]
        )

        self.assertEqual(
            result["best_reference_f1"], 1.0
        )

        self.assertIsNone(
            result["best_reference_metrics"][
                "pairwise_f1"
            ]
        )

    def test_best_score_never_below_primary(self):

        predictions = [
            self.references[0]["summary"],
            self.references[1]["summary"],
            make_summary([list(CONCEPTS)]),
            make_summary([
                [concept_id]
                for concept_id in CONCEPTS
            ]),
        ]

        for prediction in predictions:

            with self.subTest(prediction=prediction):

                result = evaluate_against_references(
                    prediction,
                    self.references,
                )

                self.assertGreaterEqual(
                    result["best_reference_f1"],
                    result["primary_reference_f1"],
                )

                self.assertGreaterEqual(
                    result["ambiguity_adjustment_pp"],
                    0.0,
                )

    def test_inputs_remain_unchanged(self):

        prediction = deepcopy(
            self.references[1]["summary"]
        )

        original_prediction = deepcopy(prediction)

        original_references = deepcopy(
            self.references
        )

        evaluate_against_references(
            prediction,
            self.references,
        )

        self.assertEqual(
            prediction,
            original_prediction,
        )

        self.assertEqual(
            self.references,
            original_references,
        )


if __name__ == "__main__":

    unittest.main(verbosity=2)
