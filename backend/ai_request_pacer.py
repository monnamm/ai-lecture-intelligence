"""Process-local, thread-safe pacing for synchronous AI generation attempts."""
import math
import time
from threading import Lock

DEFAULT_REQUESTS_PER_MINUTE = 10


class RequestPacer:
    def __init__(self, requests_per_minute=DEFAULT_REQUESTS_PER_MINUTE,
                 *, clock=time.monotonic, sleep=time.sleep):
        if type(requests_per_minute) not in (int, float) or not math.isfinite(requests_per_minute) or not 0 < requests_per_minute <= 15:
            raise ValueError("requests_per_minute must be greater than 0 and at most 15")
        self.interval_seconds = 60 / requests_per_minute
        self._clock = clock
        self._sleep = sleep
        self._lock = Lock()
        self._last_start = None

    def execute(self, operation, *args, **kwargs):
        # Hold the lock through dispatch and completion to avoid a race
        # between granting permission and actually starting the operation.
        with self._lock:
            if self._last_start is not None:
                deadline = self._last_start + self.interval_seconds
                while (remaining := deadline - self._clock()) > 0:
                    self._sleep(remaining)
            self._last_start = self._clock()
            return operation(*args, **kwargs)


production_pacer = RequestPacer()
