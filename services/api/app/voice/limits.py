"""Voice limits (T015, FR-014, FR-045). In-process state is enough: the api runs as exactly one
replica (001). Daily caps are persisted per tenant by the repository counter."""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from app.core.errors import JrError

if TYPE_CHECKING:
    from collections.abc import Iterator

    from app.tenancy.context import TenantContext
    from app.voice.config import Limits

JAKARTA = ZoneInfo("Asia/Jakarta")


def jakarta_day(now: datetime | None = None) -> str:
    return (now or datetime.now(UTC)).astimezone(JAKARTA).date().isoformat()


def next_reset(now: datetime | None = None) -> str:
    """Next 00:00 Asia/Jakarta as an ISO UTC timestamp."""
    local = (now or datetime.now(UTC)).astimezone(JAKARTA)
    midnight = (local + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    return midnight.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def _key(ctx: TenantContext) -> tuple[str, str]:
    return (ctx.tenant_id, ctx.user_id)


class VoiceLimits:
    def __init__(self, limits: Limits, clock: Callable[[], float] = time.monotonic) -> None:
        self.limits = limits
        self.clock = clock
        self._in_flight: dict[tuple[str, str], int] = {}
        self._minute: dict[tuple[str, str], deque[float]] = {}
        self._idem: dict[tuple[str, str, str], tuple[str, float]] = {}

    def daily_limit(self, ctx: TenantContext) -> int:
        return self.limits.demo_tenant_daily if ctx.tenant.demo else self.limits.tenant_daily

    def check_daily(self, ctx: TenantContext, used: int) -> None:
        limit = self.daily_limit(ctx)
        if used >= limit:
            raise JrError(
                "VOICE_LIMIT_REACHED",
                details={"scope": "daily", "limit": limit, "resetAt": next_reset()},
            )

    def check_minute(self, ctx: TenantContext) -> None:
        """Sliding 60 s window of transcription attempts per user."""
        now = self.clock()
        window = self._minute.setdefault(_key(ctx), deque())
        while window and now - window[0] >= 60:
            window.popleft()
        limit = self.limits.per_minute_per_user
        if len(window) >= limit:
            wait = max(1, int(60 - (now - window[0])))
            reset = (datetime.now(UTC) + timedelta(seconds=wait)).strftime("%Y-%m-%dT%H:%M:%SZ")
            raise JrError(
                "VOICE_LIMIT_REACHED",
                details={"scope": "minute", "limit": limit, "resetAt": reset},
            )
        window.append(now)

    @contextmanager
    def in_flight(self, ctx: TenantContext) -> Iterator[None]:
        key = _key(ctx)
        limit = self.limits.in_flight_per_user
        if self._in_flight.get(key, 0) >= limit:
            reset = (datetime.now(UTC) + timedelta(seconds=5)).strftime("%Y-%m-%dT%H:%M:%SZ")
            raise JrError(
                "VOICE_LIMIT_REACHED",
                details={"scope": "minute", "limit": limit, "resetAt": reset},
            )
        self._in_flight[key] = self._in_flight.get(key, 0) + 1
        try:
            yield
        finally:
            left = self._in_flight.get(key, 1) - 1
            if left <= 0:
                self._in_flight.pop(key, None)
            else:
                self._in_flight[key] = left

    def _prune_idem(self) -> None:
        ttl = self.limits.idempotency_minutes * 60
        now = self.clock()
        for key, (_, at) in list(self._idem.items()):
            if now - at > ttl:
                self._idem.pop(key, None)

    def remembered(self, ctx: TenantContext, client_request_id: str) -> str | None:
        self._prune_idem()
        found = self._idem.get((*_key(ctx), client_request_id))
        return found[0] if found else None

    def remember(self, ctx: TenantContext, client_request_id: str, voice_brief_id: str) -> None:
        self._idem[(*_key(ctx), client_request_id)] = (voice_brief_id, self.clock())
