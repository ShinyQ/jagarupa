"""`HealthQuery` parse and normalize (T015, FR-008 to FR-010).

Dates are inclusive `Asia/Jakarta` days; the default period is the last `defaultDays` days ending
today; spans above `maxDays`, `from` after `to` or days after today are `HEALTH_PERIOD_INVALID`.
Malformed ids are `HEALTH_FILTER_INVALID`; a well-formed brand id that is not the caller tenant's
brand is `BRAND_NOT_FOUND` (no disclosure). The previous period has the same length and ends the
day before `from`.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app.core.errors import JrError

BRAND_ID_RE = re.compile(r"^b-[0-9A-Za-z]{10,40}$")
CHANNEL_ID_RE = re.compile(r"^[a-z0-9_]{2,40}$")
ENGINE_ID_RE = re.compile(r"^[A-Za-z0-9._-]{2,60}$")
PLAN_RE = re.compile(r"^[a-z0-9_-]{2,30}$")
RULE_ID_RE = re.compile(r"^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$")
JAKARTA = ZoneInfo("Asia/Jakarta")


def today_jakarta(now: datetime | None = None) -> date:
    return (now or datetime.now(UTC)).astimezone(JAKARTA).date()


def day_of(iso_ts: str | None) -> str | None:
    """Jakarta calendar day (`YYYY-MM-DD`) of an ISO timestamp."""
    parsed = parse_ts(iso_ts)
    return parsed.astimezone(JAKARTA).date().isoformat() if parsed else None


def parse_ts(iso_ts: str | None) -> datetime | None:
    if not iso_ts:
        return None
    try:
        value = datetime.fromisoformat(str(iso_ts).replace("Z", "+00:00"))
    except ValueError:
        return None
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def utc_iso(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


@dataclass(frozen=True)
class Window:
    """Half-open UTC instant range `[start, end)` covering inclusive Jakarta days."""

    first: date
    last: date

    @property
    def start(self) -> str:
        return utc_iso(datetime.combine(self.first, time.min, JAKARTA))

    @property
    def end(self) -> str:
        return utc_iso(datetime.combine(self.last + timedelta(days=1), time.min, JAKARTA))

    @property
    def days(self) -> int:
        return (self.last - self.first).days + 1

    def contains(self, iso_ts: str | None) -> bool:
        day = day_of(iso_ts)
        return day is not None and self.first.isoformat() <= day <= self.last.isoformat()

    def dates(self) -> list[str]:
        return [(self.first + timedelta(days=i)).isoformat() for i in range(self.days)]

    def previous(self) -> Window:
        last = self.first - timedelta(days=1)
        return Window(last - timedelta(days=self.days - 1), last)

    def union(self, other: Window) -> Window:
        return Window(min(self.first, other.first), max(self.last, other.last))


@dataclass(frozen=True)
class HealthQuery:
    window: Window
    brand_id: str | None = None
    channel_id: str | None = None
    engine_id: str | None = None

    def view(self) -> dict[str, str | None]:
        return {
            "from": self.window.first.isoformat(),
            "to": self.window.last.isoformat(),
            "brandId": self.brand_id,
            "channelId": self.channel_id,
            "engineId": self.engine_id,
        }

    def canonical(self) -> dict[str, str | None]:
        return self.view()


def _date(value: str | None, name: str) -> date | None:
    if value is None or value == "":
        return None
    try:
        return date.fromisoformat(value)
    except ValueError as exc:
        raise JrError("HEALTH_PERIOD_INVALID", details={"field": name}) from exc


def parse_window(
    frm: str | None,
    to: str | None,
    *,
    default_days: int,
    max_days: int,
    today: date | None = None,
) -> Window:
    today = today or today_jakarta()
    last = _date(to, "to") or today
    first = _date(frm, "from") or (last - timedelta(days=default_days - 1))
    if first > last or last > today or (last - first).days + 1 > max_days:
        raise JrError("HEALTH_PERIOD_INVALID", details={"maxDays": max_days})
    return Window(first, last)


def check_pattern(value: str | None, pattern: re.Pattern[str], field: str) -> str | None:
    if value is None or value == "":
        return None
    if not pattern.match(value):
        raise JrError("HEALTH_FILTER_INVALID", details={"field": field})
    return value


def parse_query(
    frm: str | None,
    to: str | None,
    brand_id: str | None,
    channel_id: str | None,
    engine_id: str | None,
    *,
    default_days: int,
    max_days: int,
    tenant_brand_ids: set[str],
    known_channel: Callable[[str], bool],
    normalize_engine: Callable[[str], str | None],
    today: date | None = None,
) -> HealthQuery:
    """Normalize the query. Brand ids are checked against the caller tenant's own brand ids only
    (the tenant comes from `TenantContext`, never from the request)."""
    window = parse_window(frm, to, default_days=default_days, max_days=max_days, today=today)
    brand = check_pattern(brand_id, BRAND_ID_RE, "brandId")
    channel = check_pattern(channel_id, CHANNEL_ID_RE, "channelId")
    engine = check_pattern(engine_id, ENGINE_ID_RE, "engineId")
    if brand is not None and brand not in tenant_brand_ids:
        raise JrError("BRAND_NOT_FOUND")
    if channel is not None and not known_channel(channel):
        raise JrError("HEALTH_FILTER_INVALID", details={"field": "channelId"})
    if engine is not None:
        normalized = normalize_engine(engine)
        if normalized is None:
            raise JrError("HEALTH_FILTER_INVALID", details={"field": "engineId"})
        engine = normalized
    return HealthQuery(window, brand, channel, engine)
