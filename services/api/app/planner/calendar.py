"""Moment calendar loader (feature 014, T014, research R1).

Loads `config/moment_calendar.yaml`, validates it against `moment-calendar.v1` plus the rule
checks the flat schema cannot express, and exposes an immutable `MomentCalendar`. The api fails
readiness on an invalid calendar so the previous revision keeps serving (FR-005). The repo-level
`contracts/planner` schema is preferred; the vendored copy in `app/planner/contracts/` is used
inside the container (a contract test keeps them equal).
"""

from __future__ import annotations

import calendar as _cal
import datetime as dt
import functools
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, get_args

import yaml
from jsonschema import Draft202012Validator

from app.core.config import SERVICE_ROOT

CALENDAR_PATH = SERVICE_ROOT / "config" / "moment_calendar.yaml"
SCHEMA_NAME = "moment-calendar.v1.schema.json"
CONTRACT_SCHEMA_PATH = SERVICE_ROOT.parents[1] / "contracts" / "planner" / SCHEMA_NAME
VENDORED_SCHEMA_PATH = Path(__file__).with_name("contracts") / SCHEMA_NAME
SCHEMA_PATH = CONTRACT_SCHEMA_PATH if CONTRACT_SCHEMA_PATH.is_file() else VENDORED_SCHEMA_PATH


class CalendarError(ValueError):
    def __init__(self, errors: list[str]) -> None:
        super().__init__("; ".join(errors))
        self.errors = errors


@dataclass(frozen=True)
class ConfiguredDate:
    year: int
    date: dt.date
    end_date: dt.date | None
    verified: bool
    source: str


@dataclass(frozen=True)
class Moment:
    id: str
    name_key: str
    hint_key: str | None
    kind: str
    rule: str
    month: int | None
    day: int | None
    start_day: int | None
    end_day: int | None
    end_month_offset: int
    dates: tuple[ConfiguredDate, ...]
    window_days_before: int
    window_days_after: int
    lead_days: int
    occasion: str
    suggested_goal: str
    suggested_channels: tuple[str, ...]
    provinces: tuple[str, ...]
    source_note: str


@dataclass(frozen=True)
class MomentCalendar:
    version: str
    published_at: dt.date
    moments: tuple[Moment, ...]

    def get(self, moment_id: str) -> Moment | None:
        return next((m for m in self.moments if m.id == moment_id), None)


@functools.lru_cache
def _schema_validator() -> Draft202012Validator:
    return Draft202012Validator(json.loads(SCHEMA_PATH.read_text(encoding="utf-8")))


def _default_brief_occasions() -> set[str]:
    from app.campaign.models import Occasion

    return set(get_args(Occasion))


def _parse_date(value: Any) -> dt.date | None:
    if isinstance(value, dt.date):
        return value
    try:
        return dt.date.fromisoformat(str(value))
    except ValueError:
        return None


def _rule_errors(where: str, m: dict[str, Any], brief_occasions: set[str]) -> list[str]:
    errors: list[str] = []
    rule = m.get("rule")
    if rule == "fixed":
        month, day = m.get("month"), m.get("day")
        if month is None or day is None:
            errors.append(f"{where}: fixed rule needs month and day")
        elif day > (29 if month == 2 else _cal.monthrange(2001, month)[1]):
            errors.append(f"{where}: day {day} is not valid for month {month}")
    elif rule == "monthly_window":
        if m.get("startDay") is None or m.get("endDay") is None:
            errors.append(f"{where}: monthly_window rule needs startDay and endDay")
    elif rule == "configured":
        dates = m.get("dates")
        if dates is None:
            errors.append(f"{where}: configured rule needs dates")
        else:
            years: set[int] = set()
            for j, d in enumerate(dates):
                year = d.get("year")
                if year in years:
                    errors.append(f"{where}.dates[{j}]: duplicate year {year}")
                years.add(year)
                start = _parse_date(d.get("date"))
                end = _parse_date(d["endDate"]) if "endDate" in d else None
                if start is None:
                    errors.append(f"{where}.dates[{j}]: date is not a valid ISO date")
                    continue
                if start.year != year:
                    errors.append(f"{where}.dates[{j}]: date {start} is not in year {year}")
                if "endDate" in d and (end is None or end < start):
                    errors.append(f"{where}.dates[{j}]: endDate must be a date on or after date")
    if m.get("kind") == "regional" and not m.get("provinces"):
        errors.append(f"{where}: regional kind needs provinces")
    occasion = m.get("occasion")
    if occasion is not None and occasion not in brief_occasions:
        errors.append(f"{where}: occasion {occasion} is not a CampaignBrief occasion")
    return errors


def validate_calendar_data(
    data: dict[str, Any], brief_occasions: set[str] | None = None
) -> list[str]:
    """Return every schema and rule error of a calendar document (empty when valid)."""
    if not isinstance(data, dict):
        return ["calendar: document must be a mapping"]
    occasions = brief_occasions if brief_occasions is not None else _default_brief_occasions()
    errors = [
        f"{'/'.join(str(p) for p in e.absolute_path) or '(root)'}: {e.message}"
        for e in sorted(_schema_validator().iter_errors(data), key=lambda e: list(e.path))
    ]
    moments = data.get("moments")
    if not isinstance(moments, list):
        return errors
    seen: set[str] = set()
    for i, m in enumerate(moments):
        if not isinstance(m, dict):
            continue
        where = f"moments[{i}]({m.get('id')})"
        if m.get("id") in seen:
            errors.append(f"{where}: duplicate id")
        seen.add(m.get("id"))
        try:
            errors.extend(_rule_errors(where, m, occasions))
        except (TypeError, AttributeError) as exc:
            errors.append(f"{where}: malformed moment ({exc})")
    return errors


def _moment(m: dict[str, Any]) -> Moment:
    dates = tuple(
        ConfiguredDate(
            year=d["year"],
            date=_parse_date(d["date"]),  # type: ignore[arg-type]
            end_date=_parse_date(d["endDate"]) if "endDate" in d else None,
            verified=d["verified"],
            source=d["source"],
        )
        for d in m.get("dates") or []
    )
    return Moment(
        id=m["id"],
        name_key=m["nameKey"],
        hint_key=m.get("hintKey"),
        kind=m["kind"],
        rule=m["rule"],
        month=m.get("month"),
        day=m.get("day"),
        start_day=m.get("startDay"),
        end_day=m.get("endDay"),
        end_month_offset=m.get("endMonthOffset", 0),
        dates=dates,
        window_days_before=m["windowDaysBefore"],
        window_days_after=m["windowDaysAfter"],
        lead_days=m["leadDays"],
        occasion=m["occasion"],
        suggested_goal=m["suggestedGoal"],
        suggested_channels=tuple(m.get("suggestedChannels") or ()),
        provinces=tuple(m.get("provinces") or ()),
        source_note=m["sourceNote"],
    )


def parse_calendar(data: dict[str, Any]) -> MomentCalendar:
    errors = validate_calendar_data(data)
    if errors:
        raise CalendarError(errors)
    return MomentCalendar(
        version=data["version"],
        published_at=_parse_date(data["publishedAt"]),  # type: ignore[arg-type]
        moments=tuple(_moment(m) for m in data["moments"]),
    )


def load_calendar(path: Path | None = None) -> MomentCalendar:
    source = path or CALENDAR_PATH
    try:
        data = yaml.safe_load(source.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise CalendarError([f"{source}: {exc}"]) from exc
    return parse_calendar(data)


@functools.lru_cache
def get_calendar() -> MomentCalendar:
    return load_calendar()
