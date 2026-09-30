"""In-memory token buckets per (tenant, caller class, bucket) plus a replica bucket (research R15).

A refusal is HTTP 429 with `Retry-After` in whole seconds; calls are never queued.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from dataclasses import dataclass

from app.config import Limits

MAX_BUCKETS = 10_000


@dataclass
class TokenBucket:
    capacity: float
    per_second: float
    tokens: float
    updated: float

    def _refill(self, now: float) -> None:
        elapsed = max(0.0, now - self.updated)
        self.tokens = min(self.capacity, self.tokens + elapsed * self.per_second)
        self.updated = now

    def wait_seconds(self, now: float) -> float:
        self._refill(now)
        if self.tokens >= 1.0:
            return 0.0
        return (1.0 - self.tokens) / self.per_second

    def take(self) -> None:
        self.tokens -= 1.0


class RateLimiter:
    def __init__(self, limits: Limits, *, clock: Callable[[], float] = time.monotonic) -> None:
        self._limits = limits
        self._clock = clock
        self._buckets: dict[tuple[str, str, str], TokenBucket] = {}
        self._replica = self._new(limits.replica_per_min)

    def _new(self, per_min: int) -> TokenBucket:
        return TokenBucket(float(per_min), per_min / 60.0, float(per_min), self._clock())

    def _per_min(self, caller_class: str, bucket: str) -> int:
        if caller_class == "workflow":
            if bucket == "save":
                return self._limits.workflow_save_per_min
            return self._limits.workflow_read_per_min
        return self._limits.connection_per_min

    def _bucket(self, tenant_id: str, caller_class: str, bucket: str) -> TokenBucket:
        # Connection callers share one bucket for all tools.
        name = bucket if caller_class == "workflow" else "all"
        key = (tenant_id, caller_class, name)
        found = self._buckets.get(key)
        if found is None:
            if len(self._buckets) >= MAX_BUCKETS:
                self._evict()
            found = self._new(self._per_min(caller_class, name))
            self._buckets[key] = found
        return found

    def _evict(self) -> None:
        now = self._clock()
        for key, bucket in list(self._buckets.items()):
            if bucket.wait_seconds(now) == 0.0 and bucket.tokens >= bucket.capacity:
                del self._buckets[key]

    def check(self, tenant_id: str, caller_class: str, bucket: str) -> int:
        """Take one token; return 0 when allowed, else the Retry-After seconds."""
        now = self._clock()
        tenant = self._bucket(tenant_id, caller_class, bucket)
        wait = max(tenant.wait_seconds(now), self._replica.wait_seconds(now))
        if wait > 0.0:
            return max(1, math.ceil(wait))
        tenant.take()
        self._replica.take()
        return 0
