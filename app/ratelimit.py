import threading
import time
from collections import defaultdict, deque


class SlidingWindowLimiter:
    """Thread-safe in-memory rate limiter for form and login endpoints."""

    def __init__(self):
        self._hits = defaultdict(deque)
        self._lock = threading.Lock()

    def is_allowed(self, key: str, limit: int, window_seconds: int) -> bool:
        now = time.monotonic()
        cutoff = now - window_seconds
        with self._lock:
            bucket = self._hits[key]
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= limit:
                return False
            bucket.append(now)
            return True

    def clear(self):
        with self._lock:
            self._hits.clear()


rate_limiter = SlidingWindowLimiter()
