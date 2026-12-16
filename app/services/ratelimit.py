"""In-memory sliding-window limits on live searches (per client and site-wide)."""

import time
from collections import deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    limit: int
    window_seconds: float
    per_client: bool = True


class RateLimiter:
    def __init__(self, rules: list[Rule], clock=time.monotonic):
        self.rules = [r for r in rules if r.limit > 0]
        self.clock = clock
        self.hits: dict[tuple[int, str], deque[float]] = {}

    def allow(self, client: str) -> bool:
        now = self.clock()
        if len(self.hits) > 10_000:
            self._prune(now)
        keys = []
        for index, rule in enumerate(self.rules):
            key = (index, client if rule.per_client else "*")
            bucket = self.hits.get(key)
            while bucket and bucket[0] <= now - rule.window_seconds:
                bucket.popleft()
            if bucket and len(bucket) >= rule.limit:
                return False
            keys.append(key)
        for key in keys:
            self.hits.setdefault(key, deque()).append(now)
        return True

    def _prune(self, now: float) -> None:
        for key in list(self.hits):
            rule, bucket = self.rules[key[0]], self.hits[key]
            if not bucket or bucket[-1] <= now - rule.window_seconds:
                del self.hits[key]
