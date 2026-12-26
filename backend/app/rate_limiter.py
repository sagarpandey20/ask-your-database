"""Limits how many questions one visitor can ask per minute.

The counts are kept in memory, which is enough for one server process. With
several processes, they would need shared storage such as Redis.
"""

import math
import time
from collections import deque
from collections.abc import Callable
from functools import lru_cache
from threading import Lock

from app.config import get_settings

WINDOW_SECONDS = 60


class RateLimiter:
    def __init__(self, max_requests: int, clock: Callable[[], float] = time.monotonic) -> None:
        self._max_requests = max_requests
        self._clock = clock
        self._requests: dict[str, deque[float]] = {}
        self._lock = Lock()  # Requests run in parallel threads.

    def check(self, visitor: str) -> int:
        """Record a request. Return 0 if it is allowed, or the seconds to wait."""
        now = self._clock()
        with self._lock:
            self._forget_old_requests(now)
            times = self._requests.setdefault(visitor, deque())
            if len(times) >= self._max_requests:
                return math.ceil(times[0] + WINDOW_SECONDS - now)
            times.append(now)
            return 0

    def _forget_old_requests(self, now: float) -> None:
        """Remove requests older than one minute, and visitors with none left."""
        for visitor, times in list(self._requests.items()):
            while times and times[0] <= now - WINDOW_SECONDS:
                times.popleft()
            if not times:
                del self._requests[visitor]


@lru_cache
def get_rate_limiter() -> RateLimiter:
    return RateLimiter(get_settings().max_questions_per_minute)
