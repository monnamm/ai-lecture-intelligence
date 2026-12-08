"""Offline interruption and checkpoint recovery tests."""

import io
import os
import tempfile
import unittest

from pathlib import Path
from unittest.mock import patch

import lecture_pipeline

from lecture_checkpoint_recovery import CheckpointRecovery
from evaluation import test_lecture_pipeline as fixtures


class SimulatedInterruption(RuntimeError):
    pass


class TestCheckpointInterruption(unittest.TestCase):

    def verify_recovery(self, failure_position):

        with tempfile.TemporaryDirectory() as directory:

            root = Path(directory)
            snapshots = []
            invoked_operations = []
            interrupt = True

            class ObservedRecovery(CheckpointRecovery):

                def execute(
                    self,
                    stage,
                    inputs,
                    *,
                    operation,
                    validate,
                ):

                    def observed_operation():

                        invoked_operations.append(stage)

                        if (
                            interrupt
                            and len(invoked_operations)
                            == failure_position
                        ):
                            raise SimulatedInterruption(
                                "Intentional offline interruption"
                            )

                        return operation()

                    return super().execute(
                        stage,
                        inputs,
                        operation=observed_operation,
                        validate=validate,
                    )

                def snapshot(self):

                    result = super().snapshot()
                    snapshots.append(result)
                    return result

            def isolated_recovery(*args, **kwargs):

                kwargs["root"] = root

                return ObservedRecovery(
                    *args, **kwargs
                )

            def run_pipeline_test():

                suite = unittest.TestSuite([
                    fixtures.TestSuccessfulPipeline(
                        "test_complete_pipeline"
                    )
                ])

                output = io.StringIO()

                original_setup = (
                    fixtures.TestSuccessfulPipeline.setUp
                )

                def recovery_aware_setup(instance):

                    original_setup(instance)

                    def summary_for_chunk(transcript):

                        from copy import deepcopy

                        matches = [
                            summary
                            for summary in instance.summaries
                            if all(
                                f'[{concept["timestamp"]}]'
                                in transcript
                                for concept in summary[
                                    "key_concepts"
                                ]
                            )
                        ]

                        if len(matches) != 1:
                            raise AssertionError(
                                "Cannot uniquely identify "
                                "the requested mock chunk."
                            )

                        return deepcopy(matches[0])

                    instance.summarise.side_effect = (
                        summary_for_chunk
                    )

                with patch.object(
                    fixtures.TestSuccessfulPipeline,
                    "setUp",
                    recovery_aware_setup,
                ):
                    result = unittest.TextTestRunner(
                        stream=output,
                        verbosity=2,
                    ).run(suite)

                return result, output.getvalue()

            with patch.dict(
                os.environ,
                {"LECTURE_CHECKPOINTS_ENABLED": "1"},
            ), patch.object(
                lecture_pipeline,
                "CheckpointRecovery",
                side_effect=isolated_recovery,
            ):

                # Execution 1: deliberate interruption.

                result, output = run_pipeline_test()

                self.assertFalse(
                    result.wasSuccessful(),
                    output,
                )

                self.assertEqual(len(result.errors), 1)
                self.assertEqual(len(result.failures), 0)

                self.assertIn(
                    "SimulatedInterruption",
                    result.errors[0][1],
                )

                expected_saved = failure_position - 1

                self.assertEqual(
                    len(list(root.rglob("*.json"))),
                    expected_saved,
                )

                self.assertEqual(
                    len(invoked_operations),
                    failure_position,
                )

                print(
                    f"\n[PASS] Interruption preserved "
                    f"{expected_saved} checkpoints"
                )

                # Execution 2: resume processing.

                interrupt = False
                invoked_operations.clear()

                result, output = run_pipeline_test()

                self.assertTrue(
                    result.wasSuccessful(),
                    output,
                )

                self.assertEqual(
                    len(list(root.rglob("*.json"))),
                    6,
                )

                recovered = snapshots[-1]

                self.assertEqual(
                    recovered["total_recovered"],
                    expected_saved,
                )

                self.assertEqual(
                    recovered["total_executed"],
                    6 - expected_saved,
                )

                self.assertEqual(
                    recovered["total_saved"],
                    6 - expected_saved,
                )

                self.assertEqual(
                    len(invoked_operations),
                    6 - expected_saved,
                )

                print(
                    f"[PASS] Resumed with "
                    f"{expected_saved} recovered and "
                    f"{6 - expected_saved} new operations"
                )

                # Execution 3: complete recovery.

                invoked_operations.clear()

                result, output = run_pipeline_test()

                self.assertTrue(
                    result.wasSuccessful(),
                    output,
                )

                final = snapshots[-1]

                self.assertEqual(
                    final["total_recovered"], 6
                )

                self.assertEqual(
                    final["total_executed"], 0
                )

                self.assertEqual(
                    final["total_saved"], 0
                )

                self.assertEqual(
                    invoked_operations, []
                )

                self.assertEqual(
                    recovered["execution_fingerprint"],
                    final["execution_fingerprint"],
                )

                print(
                    "[PASS] Complete recovery without "
                    "invoking any AI operation callback"
                )

    def test_interrupted_summarisation(self):
        self.verify_recovery(failure_position=2)

    def test_interrupted_classification(self):
        self.verify_recovery(failure_position=4)

    def test_interrupted_topic_grouping(self):
        self.verify_recovery(failure_position=6)


if __name__ == "__main__":
    unittest.main()
