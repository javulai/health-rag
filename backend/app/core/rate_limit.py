"""Thread-safe, bounded, per-key sliding windows for a single API process."""

import math
import threading
import time
from collections import OrderedDict, deque
from collections.abc import Callable


class SlidingWindowLimiter:
    def __init__(
        self,
        limit: int = 10,
        window: float = 60,
        max_keys: int = 10000,
        clock: Callable[[], float] = time.monotonic,
    ):
        if limit < 1 or window <= 0 or max_keys < 1:
            raise ValueError("Limiter limits must be positive")
        self.limit = limit
        self.window = window
        self.max_keys = max_keys
        self.clock = clock
        self._buckets: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = threading.Lock()

    def retry_after(self, key: str) -> int:
        """Consume one attempt or return seconds until a retry; rejects do not extend lockout."""
        with self._lock:
            now = self.clock()
            cutoff = now - self.window
            # Ordered by last accepted attempt. Expire whole inactive buckets first.
            while self._buckets:
                first = next(iter(self._buckets))
                if self._buckets[first][-1] > cutoff:
                    break
                del self._buckets[first]
            bucket = self._buckets.get(key)
            if bucket is None:
                if len(self._buckets) >= self.max_keys:
                    # Never evict a live key: that would reset an attacker's quota.
                    oldest = next(iter(self._buckets.values()))
                    return max(1, math.ceil(oldest[-1] + self.window - now))
                bucket = deque()
                self._buckets[key] = bucket
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if len(bucket) >= self.limit:
                return max(1, math.ceil(bucket[0] + self.window - now))
            bucket.append(now)
            self._buckets.move_to_end(key)
            return 0
