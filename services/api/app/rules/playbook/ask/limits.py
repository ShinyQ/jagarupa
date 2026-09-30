"""In-process rate limits for "Tanya aturan" (FR-077): 10 questions per user per minute and 200
per tenant per hour. Single api replica (002), so memory is the source of truth."""

from __future__ import annotations

import math
import time
from collections import deque
from collections.abc import Callable

USER_LIMIT = 10
USER_WINDOW = 60.0
TENANT_LIMIT = 200
TENANT_WINDOW = 3600.0


class AskRateLimiter:
    def __init__(
        self,
        *,
        user_limit: int = USER_LIMIT,
        user_window: float = USER_WINDOW,
        tenant_limit: int = TENANT_LIMIT,
        tenant_window: float = TENANT_WINDOW,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.user_limit = user_limit
        self.user_window = user_window
        self.tenant_limit = tenant_limit
        self.tenant_window = tenant_window
        self.clock = clock
        self._users: dict[tuple[str, str], deque[float]] = {}
        self._tenants: dict[str, deque[float]] = {}

    @staticmethod
    def _trim(hits: deque[float], now: float, window: float) -> None:
        while hits and now - hits[0] >= window:
            hits.popleft()

    def acquire(self, tenant_id: str, user_id: str) -> int | None:
        """Record one question; None when allowed, else the seconds to wait (not recorded)."""
        now = self.clock()
        user = self._users.setdefault((tenant_id, user_id), deque())
        tenant = self._tenants.setdefault(tenant_id, deque())
        self._trim(user, now, self.user_window)
        self._trim(tenant, now, self.tenant_window)
        waits = []
        if len(user) >= self.user_limit:
            waits.append(self.user_window - (now - user[0]))
        if len(tenant) >= self.tenant_limit:
            waits.append(self.tenant_window - (now - tenant[0]))
        if waits:
            return max(1, math.ceil(max(waits)))
        user.append(now)
        tenant.append(now)
        return None
