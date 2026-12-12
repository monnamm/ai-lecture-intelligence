import unittest

from concurrent.futures import ThreadPoolExecutor
from threading import Event

from fastapi import HTTPException

from lecture_concurrency import (
    exclusive_ai_processing,
    is_ai_processing_active,
)


class LectureConcurrencyTests(unittest.TestCase):

    def test_initial_state_is_idle(self):
        self.assertFalse(
            is_ai_processing_active()
        )

    def test_acquisition_marks_processing_active(self):
        with exclusive_ai_processing():
            self.assertTrue(
                is_ai_processing_active()
            )

    def test_success_releases_lock(self):
        with exclusive_ai_processing():
            pass

        self.assertFalse(
            is_ai_processing_active()
        )

    def test_exception_releases_lock(self):
        with self.assertRaises(RuntimeError):
            with exclusive_ai_processing():
                raise RuntimeError("Simulated failure")

        self.assertFalse(
            is_ai_processing_active()
        )

    def test_nested_acquisition_is_rejected(self):
        with exclusive_ai_processing():
            with self.assertRaises(HTTPException) as caught:
                with exclusive_ai_processing():
                    self.fail(
                        "Conflicting operation was executed"
                    )

            self.assertEqual(
                caught.exception.status_code,
                409,
            )

            self.assertTrue(
                is_ai_processing_active()
            )

    def test_conflict_has_structured_error(self):
        with exclusive_ai_processing():
            with self.assertRaises(HTTPException) as caught:
                with exclusive_ai_processing():
                    pass

            self.assertEqual(
                caught.exception.detail["code"],
                "ai_processing_busy",
            )

            self.assertFalse(
                caught.exception.headers
            )

    def test_concurrent_thread_is_rejected(self):
        started = Event()
        release = Event()

        def first_operation():
            with exclusive_ai_processing():
                started.set()

                if not release.wait(timeout=5):
                    raise TimeoutError(
                        "Test operation was not released"
                    )

        def second_operation():
            with exclusive_ai_processing():
                return "Unexpected execution"

        with ThreadPoolExecutor(max_workers=2) as pool:
            first = pool.submit(first_operation)

            try:
                self.assertTrue(
                    started.wait(timeout=3)
                )

                second = pool.submit(second_operation)

                with self.assertRaises(HTTPException) as caught:
                    second.result(timeout=2)

                self.assertEqual(
                    caught.exception.status_code,
                    409,
                )

                self.assertTrue(
                    is_ai_processing_active()
                )

            finally:
                release.set()

            first.result(timeout=3)

        self.assertFalse(
            is_ai_processing_active()
        )

    def test_manual_retry_after_release_succeeds(self):
        with exclusive_ai_processing():
            pass

        with exclusive_ai_processing():
            self.assertTrue(
                is_ai_processing_active()
            )

        self.assertFalse(
            is_ai_processing_active()
        )

    def test_reacquisition_after_failure_succeeds(self):
        with self.assertRaises(ValueError):
            with exclusive_ai_processing():
                raise ValueError("Simulated failure")

        with exclusive_ai_processing():
            self.assertTrue(
                is_ai_processing_active()
            )

        self.assertFalse(
            is_ai_processing_active()
        )


if __name__ == "__main__":
    unittest.main()
