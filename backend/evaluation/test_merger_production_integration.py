"""
Offline integration tests for the conservative production merger.

All AI operations use existing mocked pipeline fixtures.
"""

from copy import deepcopy
import unittest

import lecture_pipeline

from lecture_merger_experimental import (
    merge_chunk_summaries_conservative,
)

from evaluation.test_lecture_pipeline import (
    PipelineTestCase,
)


class TestMergerProductionIntegration(PipelineTestCase):

    def prepare_distinct_explanations(self):
        summaries = deepcopy(self.summaries)

        summaries[1]["key_concepts"][0]["explanation"] = (
            "חזרה על מנגנון המעברים."
        )

        self.summarise.side_effect = summaries

        self.generate.return_value = {
            "sections": [
                {
                    "title": "אוטומטים ומעברים",
                    "concept_ids": [
                        "C001",
                        "C002",
                        "C003",
                    ],
                },
                {
                    "title": "הוכחות באינדוקציה",
                    "concept_ids": ["C004"],
                },
            ],
        }

        return summaries

    def flatten_concepts(self, result):
        return [
            concept
            for section in result["sections"]
            for concept in section["concepts"]
        ]

    def test_production_merger_identity(self):
        self.assertIs(
            lecture_pipeline.merge_chunk_summaries,
            merge_chunk_summaries_conservative,
        )

    def test_genuine_duplicate_removed(self):
        result = self.run_pipeline()

        self.assertEqual(
            result["total_concepts"],
            3,
        )

        metadata = result["processing_metadata"]

        self.assertEqual(
            metadata["extracted_concept_count"],
            4,
        )

        self.assertEqual(
            metadata["removed_duplicate_count"],
            1,
        )

    def test_distinct_explanations_preserved(self):
        self.prepare_distinct_explanations()

        result = self.run_pipeline()

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["total_concepts"], 4)

        transitions = [
            item
            for item in self.flatten_concepts(result)
            if item["concept"] == "מעבר בין מצבים"
        ]

        self.assertEqual(len(transitions), 2)

        self.assertEqual(
            {
                item["explanation"]
                for item in transitions
            },
            {
                "מעבר בין מצבים בהתאם לסמל הקלט.",
                "חזרה על מנגנון המעברים.",
            },
        )

    def test_restored_record_provenance(self):
        self.prepare_distinct_explanations()

        result = self.run_pipeline()

        transitions = [
            item
            for item in self.flatten_concepts(result)
            if item["concept"] == "מעבר בין מצבים"
        ]

        self.assertEqual(
            {
                (
                    item["timestamp"],
                    item["source_chunk"],
                )
                for item in transitions
            },
            {
                ("00:02:00", 1),
                ("00:05:30", 2),
            },
        )

    def test_all_retained_records_classified(self):
        self.prepare_distinct_explanations()

        result = self.run_pipeline()

        self.assertEqual(
            self.classify.call_count,
            4,
        )

        self.assertEqual(
            sum(
                result["classification_counts"].values()
            ),
            4,
        )

        self.assertEqual(
            result["classification_counts"]["explained"],
            3,
        )

        self.assertEqual(
            result["classification_counts"]["mentioned"],
            1,
        )

    def test_four_concept_grouping_integrity(self):
        self.prepare_distinct_explanations()

        result = self.run_pipeline()

        concepts = self.flatten_concepts(result)

        self.assertEqual(len(concepts), 4)

        self.assertEqual(
            {
                item["concept_id"]
                for item in concepts
            },
            {
                "C001",
                "C002",
                "C003",
                "C004",
            },
        )

        self.assertEqual(result["section_count"], 2)

        self.assertTrue(
            result["validation"]
            ["all_concept_timestamps_valid"]
        )

        self.assertTrue(
            result["validation"]
            ["concept_integrity"]["valid"]
        )

    def test_additional_operation_accounting(self):
        self.prepare_distinct_explanations()

        result = self.run_pipeline()

        metadata = result["processing_metadata"]

        self.assertEqual(
            metadata["extracted_concept_count"],
            4,
        )

        self.assertEqual(
            metadata["merged_concept_count"],
            4,
        )

        self.assertEqual(
            metadata["removed_duplicate_count"],
            0,
        )

        self.assertEqual(
            metadata["summarisation_operations"],
            2,
        )

        self.assertEqual(
            metadata["classification_operations"],
            4,
        )

        self.assertEqual(
            metadata["topic_grouping_operations"],
            1,
        )

        self.assertEqual(
            metadata["retry_telemetry"]
            ["successful_operations"],
            4,
        )


if __name__ == "__main__":
    unittest.main()
