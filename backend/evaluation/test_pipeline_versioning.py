"""Offline regression tests for production pipeline versioning."""

import unittest

import lecture_pipeline

from lecture_merger_experimental import (
    MERGER_VERSION,
    merge_chunk_summaries_conservative,
)

from evaluation.test_lecture_pipeline import (
    PipelineTestCase,
)


class TestPipelineVersioning(PipelineTestCase):

    def test_pipeline_version(self):
        result = self.run_pipeline()

        self.assertEqual(
            result["pipeline_version"],
            "1.1.0",
        )

    def test_merger_version(self):
        result = self.run_pipeline()

        self.assertEqual(
            result["processing_metadata"]["merger_version"],
            MERGER_VERSION,
        )

    def test_merger_method(self):
        result = self.run_pipeline()

        self.assertEqual(
            result["processing_metadata"]["merger_method"],
            "conservative",
        )

    def test_production_merger_identity(self):
        self.assertIs(
            lecture_pipeline.merge_chunk_summaries,
            merge_chunk_summaries_conservative,
        )

    def test_topic_grouping_configuration_unchanged(self):
        result = self.run_pipeline()

        self.assertEqual(
            result["configuration"],
            "v3_timestamp_hidden",
        )


if __name__ == "__main__":
    unittest.main()
