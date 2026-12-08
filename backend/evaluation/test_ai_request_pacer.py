import unittest
from concurrent.futures import ThreadPoolExecutor
from ai_request_pacer import RequestPacer


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.waits = []
§
    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.waits.append(seconds)
        self.now += seconds


class TestRequestPacer(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.pacer = RequestPacer(clock=self.clock.clock, sleep=self.clock.sleep)

    def test_first_attempt_immediate(self):
        self.assertEqual(self.pacer.execute(self.clock.clock), 0)
        self.assertEqual(self.clock.waits, [])

    def test_spacing(self):
        self.assertEqual([self.pacer.execute(self.clock.clock) for _ in range(25)], list(range(0, 150, 6)))

    def test_slow_operation(self):
        self.pacer.execute(self.clock.sleep, 8)
        self.assertEqual(self.pacer.execute(self.clock.clock), 8)
        self.assertEqual(self.clock.waits, [8])

    def test_failed_attempt_consumes_slot(self):
        def fail():
            raise RuntimeError('simulated')
        with self.assertRaises(RuntimeError):
            self.pacer.execute(fail)
        self.assertEqual(self.pacer.execute(self.clock.clock), 6)

    def test_concurrent_operations(self):
        with ThreadPoolExecutor(max_workers=5) as pool:
            starts = list(pool.map(lambda _: self.pacer.execute(self.clock.clock), range(20)))
        self.assertEqual(sorted(starts), list(range(0, 120, 6)))

    def test_arguments_and_result(self):
        self.assertEqual(self.pacer.execute(lambda x, *, y: x+y, 2, y=3), 5)

    def test_invalid_settings(self):
        for rate in (0, -1, 16, True, float('nan'), float('inf'), '10'):
            with self.subTest(rate=rate), self.assertRaises(ValueError):
                RequestPacer(rate)


if __name__ == '__main__':
    unittest.main()
