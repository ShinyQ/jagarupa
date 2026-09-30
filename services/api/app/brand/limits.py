"""Kit run limits (`config/brand/limits.yaml`, one set, no tier): 1 active kit run per tenant and
at most `maxRunsPer24h` admissions in a rolling 24 hour window (with the reset time)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta

from app.brand.models import Brand, KitRunStamp
from app.core.ids import iso, utcnow

WINDOW = timedelta(hours=24)


@dataclass
class CapState:
    remaining: int
    reset_at: str | None


def _parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def window(brand: Brand, now: datetime | None = None) -> list[KitRunStamp]:
    now = now or utcnow()
    return [s for s in brand.kitRunsWindow if now - _parse(s.at) < WINDOW]


def cap_state(brand: Brand | None, limit: int, now: datetime | None = None) -> CapState:
    if brand is None:
        return CapState(remaining=limit, reset_at=None)
    stamps = window(brand, now)
    remaining = max(0, limit - len(stamps))
    reset = None
    if stamps and remaining == 0:
        oldest = min(_parse(s.at) for s in stamps)
        reset = iso(oldest + WINDOW)
    return CapState(remaining=remaining, reset_at=reset)


def record(brand: Brand, run_id: str, now: datetime | None = None) -> None:
    now = now or utcnow()
    brand.kitRunsWindow = [*window(brand, now), KitRunStamp(at=iso(now), runId=run_id)]
