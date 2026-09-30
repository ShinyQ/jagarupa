"""Occurrence resolver (feature 014, research R3, FR-001 to FR-006).

Resolves the moments of the versioned calendar (and tenant custom moments) into dated occurrences
for a month range in the tenant time zone. Hijri and lunar dates are never computed: `configured`
moments only have the dates entered per year in `moment_calendar.yaml`; a missing year is `unset`.
Occurrence ids are deterministic (`<momentId>:<YYYY-MM-DD>` or `<customMomentId>:<date>`) so plans,
reminders and dedupe refer to the same occurrence across calendar versions.
"""

from __future__ import annotations

import calendar as _cal
from dataclasses import dataclass, replace
from datetime import date, datetime, timedelta
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

if TYPE_CHECKING:
    from app.planner.calendar import Moment, MomentCalendar

DEFAULT_TZ = "Asia/Jakarta"
CUSTOM_WINDOW_BEFORE = 3
CUSTOM_LEAD_DAYS = 7


@dataclass(frozen=True)
class Occurrence:
    occurrence_id: str
    source: str  # calendar | custom
    moment_id: str | None
    custom_moment_id: str | None
    name_key: str
    kind: str
    date: date | None
    end_date: date | None
    window_start: date | None
    window_end: date | None
    lead_start: date | None
    latest_start: date | None
    date_status: str  # set | unverified | unset
    occasion: str
    suggested_goal: str | None = None
    suggested_channels: tuple[str, ...] = ()
    hint_key: str | None = None
    source_note: str | None = None
    custom_name: str | None = None
    calendar_version: str = ""

    def view(self, covered: bool) -> dict[str, Any]:
        def d(value: date | None) -> str | None:
            return value.isoformat() if value else None

        out: dict[str, Any] = {
            "occurrenceId": self.occurrence_id,
            "source": self.source,
            "nameKey": self.name_key,
            "kind": self.kind,
            "date": d(self.date),
            "endDate": d(self.end_date),
            "windowStart": d(self.window_start),
            "windowEnd": d(self.window_end),
            "leadStart": d(self.lead_start),
            "latestStart": d(self.latest_start),
            "dateStatus": self.date_status,
            "occasion": self.occasion,
            "coveredByPlan": covered,
        }
        optional = {
            "momentId": self.moment_id,
            "customMomentId": self.custom_moment_id,
            "customName": self.custom_name,
            "hintKey": self.hint_key,
            "sourceNote": self.source_note,
            "suggestedGoal": self.suggested_goal,
            "suggestedChannels": list(self.suggested_channels) or None,
        }
        out.update({k: v for k, v in optional.items() if v is not None})
        return out


def today_in(tz: str | None, now: datetime | None = None) -> date:
    zone = ZoneInfo(tz or DEFAULT_TZ)
    return (now or datetime.now(zone)).astimezone(zone).date()


def parse_month(value: str) -> tuple[int, int]:
    year, month = value.split("-")
    return int(year), int(month)


def month_add(year: int, month: int, n: int) -> tuple[int, int]:
    index = year * 12 + (month - 1) + n
    return index // 12, index % 12 + 1


def months_between(a: tuple[int, int], b: tuple[int, int]) -> int:
    return (b[0] * 12 + b[1]) - (a[0] * 12 + a[1])


def month_range(from_month: str, months: int) -> tuple[date, date]:
    year, month = parse_month(from_month)
    start = date(year, month, 1)
    ey, em = month_add(year, month, months - 1)
    return start, date(ey, em, _cal.monthrange(ey, em)[1])


def _clamp_day(year: int, month: int, day: int) -> date:
    return date(year, month, min(day, _cal.monthrange(year, month)[1]))


def _dated(
    moment: Moment,
    start: date,
    end: date | None,
    status: str,
    buffer_days: int,
    version: str,
) -> Occurrence:
    last = end or start
    return Occurrence(
        occurrence_id=f"{moment.id}:{start.isoformat()}",
        source="calendar",
        moment_id=moment.id,
        custom_moment_id=None,
        name_key=moment.name_key,
        kind=moment.kind,
        date=start,
        end_date=end,
        window_start=start - timedelta(days=moment.window_days_before),
        window_end=last + timedelta(days=moment.window_days_after),
        lead_start=start - timedelta(days=moment.lead_days),
        latest_start=start - timedelta(days=buffer_days),
        date_status=status,
        occasion=moment.occasion,
        suggested_goal=moment.suggested_goal,
        suggested_channels=tuple(moment.suggested_channels),
        hint_key=moment.hint_key,
        source_note=moment.source_note,
        calendar_version=version,
    )


def _unset(moment: Moment, year: int, version: str) -> Occurrence:
    # Placeholder id on 1 January of the year: never plannable (MOMENT_DATE_UNSET).
    return Occurrence(
        occurrence_id=f"{moment.id}:{year:04d}-01-01",
        source="calendar",
        moment_id=moment.id,
        custom_moment_id=None,
        name_key=moment.name_key,
        kind=moment.kind,
        date=None,
        end_date=None,
        window_start=None,
        window_end=None,
        lead_start=None,
        latest_start=None,
        date_status="unset",
        occasion=moment.occasion,
        suggested_goal=moment.suggested_goal,
        suggested_channels=tuple(moment.suggested_channels),
        hint_key=moment.hint_key,
        source_note=moment.source_note,
        calendar_version=version,
    )


def moment_occurrences(
    moment: Moment, start: date, end: date, buffer_days: int, version: str
) -> list[Occurrence]:
    """Occurrences of one calendar moment whose date falls in [start, end]."""
    out: list[Occurrence] = []
    if moment.rule == "fixed":
        for year in range(start.year, end.year + 1):
            try:
                day = date(year, int(moment.month), int(moment.day))
            except ValueError:
                continue
            if start <= day <= end:
                out.append(_dated(moment, day, None, "set", buffer_days, version))
    elif moment.rule == "monthly_window":
        # One occurrence per month: the window opens on `startDay` of the month and closes on
        # `endDay` `endMonthOffset` months later (payday 25 to 1).
        y, m = start.year, start.month
        while date(y, m, 1) <= end:
            first = _clamp_day(y, m, int(moment.start_day))
            ey, em = month_add(y, m, int(moment.end_month_offset or 0))
            last = _clamp_day(ey, em, int(moment.end_day))
            if start <= first <= end:
                out.append(_dated(moment, first, last, "set", buffer_days, version))
            y, m = month_add(y, m, 1)
    else:
        years = {d.year for d in moment.dates}
        for conf in moment.dates:
            if start <= conf.date <= end:
                status = "set" if conf.verified else "unverified"
                out.append(_dated(moment, conf.date, conf.end_date, status, buffer_days, version))
        for year in range(start.year, end.year + 1):
            if year not in years:
                out.append(_unset(moment, year, version))
    return out


def custom_occurrence(
    doc: dict[str, Any],
    buffer_days: int,
    version: str,
    window_before: int = CUSTOM_WINDOW_BEFORE,
    lead_days: int = CUSTOM_LEAD_DAYS,
) -> Occurrence:
    day = date.fromisoformat(doc["date"])
    end = date.fromisoformat(doc["endDate"]) if doc.get("endDate") else None
    return Occurrence(
        occurrence_id=f"{doc['id']}:{day.isoformat()}",
        source="custom",
        moment_id=None,
        custom_moment_id=doc["id"],
        name_key="moments.custom.name",
        kind="custom",
        date=day,
        end_date=end,
        window_start=day - timedelta(days=window_before),
        window_end=end or day,
        lead_start=day - timedelta(days=lead_days),
        latest_start=day - timedelta(days=buffer_days),
        date_status="set",
        occasion="local_event",
        suggested_goal="occasion",
        custom_name=doc.get("name"),
        calendar_version=version,
    )


def resolve(
    calendar: MomentCalendar,
    from_month: str,
    months: int,
    *,
    province: str | None = None,
    custom_moments: list[dict[str, Any]] | None = None,
    buffer_days: int = 2,
    custom_timing: tuple[int, int] = (CUSTOM_WINDOW_BEFORE, CUSTOM_LEAD_DAYS),
) -> list[Occurrence]:
    """All occurrences in the month range, sorted by date (unset ones last), regional moments only
    for the tenant's province."""
    start, end = month_range(from_month, months)
    out: list[Occurrence] = []
    for moment in calendar.moments:
        if moment.provinces and (province is None or province not in moment.provinces):
            continue
        out.extend(moment_occurrences(moment, start, end, buffer_days, calendar.version))
    for doc in custom_moments or []:
        occ = custom_occurrence(doc, buffer_days, calendar.version, *custom_timing)
        if occ.date is not None and start <= occ.date <= end:
            out.append(occ)
    out.sort(key=lambda o: (o.date is None, o.date or date.max, o.occurrence_id))
    return out


def find(
    calendar: MomentCalendar,
    occurrence_id: str,
    *,
    province: str | None = None,
    custom_moments: list[dict[str, Any]] | None = None,
    buffer_days: int = 2,
    custom_timing: tuple[int, int] = (CUSTOM_WINDOW_BEFORE, CUSTOM_LEAD_DAYS),
) -> Occurrence | None:
    """Resolve one occurrence id (of the current calendar version) or None."""
    key, _, day = occurrence_id.partition(":")
    try:
        when = date.fromisoformat(day)
    except ValueError:
        return None
    month = f"{when.year:04d}-{when.month:02d}"
    for occ in resolve(
        calendar,
        month,
        1,
        province=province,
        custom_moments=custom_moments,
        buffer_days=buffer_days,
        custom_timing=custom_timing,
    ):
        if occ.occurrence_id == occurrence_id:
            return occ
    if key.startswith("cm-"):
        return None
    moment = calendar.get(key)
    if moment is not None and moment.rule == "configured":
        if all(d.year != when.year for d in moment.dates):
            return _unset(moment, when.year, calendar.version)
    return None


def re_resolve(
    calendar: MomentCalendar, moment_id: str, year: int, buffer_days: int = 2
) -> Occurrence | None:
    """Occurrence of a calendar moment in a year under the current calendar version (FR-006):
    used when a plan's `calendarVersion` differs. Monthly moments keep their month (use `find`)."""
    moment = calendar.get(moment_id)
    if moment is None:
        return None
    found = moment_occurrences(
        moment, date(year, 1, 1), date(year, 12, 31), buffer_days, calendar.version
    )
    dated = [o for o in found if o.date is not None]
    if dated:
        return dated[0]
    return found[0] if found else None


def with_version(occ: Occurrence, version: str) -> Occurrence:
    return replace(occ, calendar_version=version)
