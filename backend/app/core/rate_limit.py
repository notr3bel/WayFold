import time
from collections import OrderedDict, deque
from threading import Lock


class InMemoryRateLimiter:
    """
    Bounded sliding-window in-memory rate limiter.

    - Removes expired timestamps on every check.
    - Periodically prunes inactive client buckets.
    - Bounds total tracked clients via LRU eviction to prevent memory exhaustion.

    Limitation: State is process-local. In multi-worker or multi-instance deployments,
    each process maintains independent counters; use an API gateway or shared store
    for global rate limiting.
    """

    def __init__(
        self,
        max_requests: int = 120,
        window_seconds: int = 60,
        max_clients: int = 10_000,
        cleanup_interval_seconds: int = 60,
    ) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self.max_clients = max_clients
        self.cleanup_interval_seconds = cleanup_interval_seconds
        self._buckets: OrderedDict[str, deque[float]] = OrderedDict()
        self._lock = Lock()
        self._last_cleanup = time.monotonic()

    def _prune_expired(self, now: float) -> None:
        cutoff = now - self.window_seconds
        stale_keys: list[str] = []
        for client_key, bucket in self._buckets.items():
            while bucket and bucket[0] <= cutoff:
                bucket.popleft()
            if not bucket:
                stale_keys.append(client_key)
        for client_key in stale_keys:
            del self._buckets[client_key]
        self._last_cleanup = now

    def is_allowed(self, key: str) -> tuple[bool, int]:
        """Return (allowed, retry_after_seconds) for the given client key."""
        now = time.monotonic()
        cutoff = now - self.window_seconds

        with self._lock:
            if now - self._last_cleanup >= self.cleanup_interval_seconds:
                self._prune_expired(now)

            bucket = self._buckets.get(key)
            if bucket is None:
                if len(self._buckets) >= self.max_clients:
                    self._prune_expired(now)
                    while len(self._buckets) >= self.max_clients:
                        self._buckets.popitem(last=False)
                bucket = deque()
                self._buckets[key] = bucket
            else:
                self._buckets.move_to_end(key)
                while bucket and bucket[0] <= cutoff:
                    bucket.popleft()

            if len(bucket) >= self.max_requests:
                retry_after = max(1, int(self.window_seconds - (now - bucket[0])) + 1)
                return False, retry_after

            bucket.append(now)
            return True, 0

    def tracked_clients(self) -> int:
        with self._lock:
            return len(self._buckets)

    def reset(self) -> None:
        with self._lock:
            self._buckets.clear()
            self._last_cleanup = time.monotonic()
