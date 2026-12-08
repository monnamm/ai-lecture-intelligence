"""Offline tests for isolated live validation."""

import unittest

from copy import deepcopy
from unittest.mock import patch

from evaluation import (
    run_live_lecture_validation as historical,
)

from evaluation import (
    run_live_lecture_validation_v2_1 as candidate,
)


class TestIsolatedLiveRunner(unittest.TestCase):

    def setUp(self):
        self.response = {
            "study_guide": {
                "pipeline_version": "1.1.0",
                "processing_metadata": {
                    "merger_version": "2.1.0-experimental",
                    "merger_method": "conservative",
                },
            }
        }

    def test_correct_version_metadata(self):
        result = candidate.validate_version_metadata(
            self.response
        )

        self.assertEqual(
            result["pipeline_version"],
            "1.1.0",
        )

    def test_old_pipeline_rejected(self):
        response = deepcopy(self.response)
        response["study_guide"]["pipeline_version"] = "1.0.0"

        with self.assertRaises(ValueError):
            candidate.validate_version_metadata(response)

    def test_wrong_merger_version_rejected(self):
        response = deepcopy(self.response)

        response["study_guide"]["processing_metadata"][
            "merger_version"
        ] = "1.0.0"

        with self.assertRaises(ValueError):
            candidate.validate_version_metadata(response)

    def test_wrong_merger_method_rejected(self):
        response = deepcopy(self.response)

        response["study_guide"]["processing_metadata"][
            "merger_method"
        ] = "alias_based"

        with self.assertRaises(ValueError):
            candidate.validate_version_metadata(response)

    def test_missing_version_metadata_rejected(self):
        response = deepcopy(self.response)

        del response["study_guide"]["processing_metadata"][
            "merger_version"
        ]

        with self.assertRaises(ValueError):
            candidate.validate_version_metadata(response)

    def test_output_directory_isolated(self):
        self.assertNotEqual(
            candidate.OUTPUT_DIR.resolve(),
            historical.OUTPUT_DIR.resolve(),
        )

    def test_response_path_isolated(self):
        self.assertNotEqual(
            candidate.RESPONSE_PATH.resolve(),
            historical.RESPONSE_PATH.resolve(),
        )

    def test_manifest_path_isolated(self):
        self.assertNotEqual(
            candidate.EXECUTION_MANIFEST.resolve(),
            historical.EXECUTION_MANIFEST.resolve(),
        )

    def test_runner_version_changed(self):
        self.assertEqual(
            candidate.RUNNER_VERSION,
            "3.0.0",
        )

        self.assertNotEqual(
            candidate.RUNNER_VERSION,
            historical.RUNNER_VERSION,
        )


if __name__ == "__main__":
    unittest.main()
