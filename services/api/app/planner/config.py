"""Planner configuration (`config/planner.yaml`, feature 014, data-model section 10)."""

from __future__ import annotations

import copy
import functools
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from app.core.config import SERVICE_ROOT

PLANNER_CONFIG_PATH = SERVICE_ROOT / "config" / "planner.yaml"

_SECTIONS = {
    "limits": {
        "maxItemsPerPlan",
        "maxActivePlans",
        "maxMonths",
        "viewMonthsAhead",
        "maxCustomMoments",
        "customRangeMaxDays",
    },
    "demo": {"maxItemsPerPlan", "maxActivePlans"},
    "dispatch": {
        "tickSeconds",
        "globalMaxInflight",
        "claimStaleTicks",
        "retryableReasons",
        "maxRetries",
    },
    "schedule": {
        "approvalBufferDays",
        "typicalItemMinutes",
        "customWindowDaysBefore",
        "customLeadDays",
    },
    "reminders": {"momentUpcomingDays", "itemsWaitingDays", "notBeforeLocalHour"},
    "seriesCheck": {"target", "minItems", "weights", "caps", "nearDuplicate"},
    "estimate": {"concurrency"},
}
_WEIGHT_KEYS = {"preset", "palette", "brightness", "contrast"}
_CAP_KEYS = {"paletteDeltaE", "brightness", "contrast"}
_NEAR_DUP_KEYS = {"cosineMin", "phashMax"}


@dataclass(frozen=True)
class Limits:
    max_items_per_plan: int
    max_active_plans: int
    max_months: int
    view_months_ahead: int
    max_custom_moments: int
    custom_range_max_days: int


@dataclass(frozen=True)
class DemoLimits:
    max_items_per_plan: int
    max_active_plans: int


@dataclass(frozen=True)
class Dispatch:
    tick_seconds: int
    global_max_inflight: int
    claim_stale_ticks: int
    retryable_reasons: tuple[str, ...]
    max_retries: int


@dataclass(frozen=True)
class Schedule:
    approval_buffer_days: int
    typical_item_minutes: int
    custom_window_days_before: int = 3
    custom_lead_days: int = 7


@dataclass(frozen=True)
class Reminders:
    moment_upcoming_days: int
    items_waiting_days: int
    not_before_local_hour: int


@dataclass(frozen=True)
class SeriesWeights:
    preset: float
    palette: float
    brightness: float
    contrast: float


@dataclass(frozen=True)
class SeriesCaps:
    palette_delta_e: float
    brightness: float
    contrast: float


@dataclass(frozen=True)
class NearDuplicate:
    cosine_min: float
    phash_max: int


@dataclass(frozen=True)
class SeriesCheck:
    target: int
    min_items: int
    weights: SeriesWeights
    caps: SeriesCaps
    near_duplicate: NearDuplicate


@dataclass(frozen=True)
class Estimate:
    concurrency: int


@dataclass(frozen=True)
class PlannerConfig:
    limits: Limits
    demo: DemoLimits
    dispatch: Dispatch
    schedule: Schedule
    reminders: Reminders
    series_check: SeriesCheck
    estimate: Estimate
    series_check_raw: dict[str, Any]


def _keys(where: str, value: Any, expected: set[str], errors: list[str]) -> dict[str, Any]:
    if not isinstance(value, dict):
        errors.append(f"{where}: must be a mapping")
        return {}
    missing, extra = expected - value.keys(), value.keys() - expected
    if missing:
        errors.append(f"{where}: missing {sorted(missing)}")
    if extra:
        errors.append(f"{where}: unknown {sorted(extra)}")
    return value


def _int(where: str, value: Any, errors: list[str], minimum: int = 1, maximum: int | None = None):
    if isinstance(value, bool) or not isinstance(value, int):
        errors.append(f"{where}: must be an integer")
    elif value < minimum or (maximum is not None and value > maximum):
        bound = f"{minimum}..{maximum}" if maximum is not None else f">= {minimum}"
        errors.append(f"{where}: must be {bound}")
    return value


def _num(where: str, value: Any, errors: list[str], minimum: float, maximum: float | None = None):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        errors.append(f"{where}: must be a number")
    elif value < minimum or (maximum is not None and value > maximum):
        errors.append(f"{where}: out of range")
    return value


def validate_planner_data(data: Any) -> list[str]:
    errors: list[str] = []
    root = _keys("planner", data, set(_SECTIONS), errors)
    sections = {name: _keys(name, root.get(name), keys, errors) for name, keys in _SECTIONS.items()}
    if errors:
        return errors

    for name in ("limits", "demo", "schedule", "estimate"):
        for key, value in sections[name].items():
            _int(f"{name}.{key}", value, errors)

    d = sections["dispatch"]
    for key in ("tickSeconds", "globalMaxInflight", "claimStaleTicks"):
        _int(f"dispatch.{key}", d[key], errors)
    _int("dispatch.maxRetries", d["maxRetries"], errors, minimum=0)
    reasons = d["retryableReasons"]
    if (
        not isinstance(reasons, list)
        or not all(isinstance(r, str) and r for r in reasons)
        or len(set(reasons)) != len(reasons)
    ):
        errors.append("dispatch.retryableReasons: must be a list of unique non-empty strings")

    r = sections["reminders"]
    _int("reminders.momentUpcomingDays", r["momentUpcomingDays"], errors)
    _int("reminders.itemsWaitingDays", r["itemsWaitingDays"], errors)
    _int("reminders.notBeforeLocalHour", r["notBeforeLocalHour"], errors, minimum=0, maximum=23)

    lim, demo = sections["limits"], sections["demo"]
    for key in ("maxItemsPerPlan", "maxActivePlans"):
        if isinstance(demo[key], int) and isinstance(lim[key], int) and demo[key] > lim[key]:
            errors.append(f"demo.{key}: must not exceed limits.{key}")

    s = sections["seriesCheck"]
    _int("seriesCheck.target", s["target"], errors, minimum=0, maximum=100)
    _int("seriesCheck.minItems", s["minItems"], errors, minimum=2)
    weights = _keys("seriesCheck.weights", s["weights"], _WEIGHT_KEYS, errors)
    if weights and weights.keys() == _WEIGHT_KEYS:
        for key, value in weights.items():
            _num(f"seriesCheck.weights.{key}", value, errors, 0.0, 1.0)
        if all(isinstance(v, (int, float)) for v in weights.values()) and not math.isclose(
            sum(weights.values()), 1.0, abs_tol=1e-6
        ):
            errors.append("seriesCheck.weights: must sum to 1")
    caps = _keys("seriesCheck.caps", s["caps"], _CAP_KEYS, errors)
    for key, value in caps.items():
        if key in _CAP_KEYS and (_num(f"seriesCheck.caps.{key}", value, errors, 0.0) == 0):
            errors.append(f"seriesCheck.caps.{key}: must be positive")
    near = _keys("seriesCheck.nearDuplicate", s["nearDuplicate"], _NEAR_DUP_KEYS, errors)
    if "cosineMin" in near:
        _num("seriesCheck.nearDuplicate.cosineMin", near["cosineMin"], errors, 0.0, 1.0)
    if "phashMax" in near:
        _int("seriesCheck.nearDuplicate.phashMax", near["phashMax"], errors, minimum=0, maximum=64)
    return errors


def parse_planner_config(data: Any) -> PlannerConfig:
    errors = validate_planner_data(data)
    if errors:
        raise ValueError("; ".join(errors))
    lim, demo, disp = data["limits"], data["demo"], data["dispatch"]
    sched, rem, sc = data["schedule"], data["reminders"], data["seriesCheck"]
    return PlannerConfig(
        limits=Limits(
            max_items_per_plan=lim["maxItemsPerPlan"],
            max_active_plans=lim["maxActivePlans"],
            max_months=lim["maxMonths"],
            view_months_ahead=lim["viewMonthsAhead"],
            max_custom_moments=lim["maxCustomMoments"],
            custom_range_max_days=lim["customRangeMaxDays"],
        ),
        demo=DemoLimits(
            max_items_per_plan=demo["maxItemsPerPlan"], max_active_plans=demo["maxActivePlans"]
        ),
        dispatch=Dispatch(
            tick_seconds=disp["tickSeconds"],
            global_max_inflight=disp["globalMaxInflight"],
            claim_stale_ticks=disp["claimStaleTicks"],
            retryable_reasons=tuple(disp["retryableReasons"]),
            max_retries=disp["maxRetries"],
        ),
        schedule=Schedule(
            approval_buffer_days=sched["approvalBufferDays"],
            typical_item_minutes=sched["typicalItemMinutes"],
            custom_window_days_before=sched["customWindowDaysBefore"],
            custom_lead_days=sched["customLeadDays"],
        ),
        reminders=Reminders(
            moment_upcoming_days=rem["momentUpcomingDays"],
            items_waiting_days=rem["itemsWaitingDays"],
            not_before_local_hour=rem["notBeforeLocalHour"],
        ),
        series_check=SeriesCheck(
            target=sc["target"],
            min_items=sc["minItems"],
            weights=SeriesWeights(**sc["weights"]),
            caps=SeriesCaps(
                palette_delta_e=sc["caps"]["paletteDeltaE"],
                brightness=sc["caps"]["brightness"],
                contrast=sc["caps"]["contrast"],
            ),
            near_duplicate=NearDuplicate(
                cosine_min=sc["nearDuplicate"]["cosineMin"],
                phash_max=sc["nearDuplicate"]["phashMax"],
            ),
        ),
        estimate=Estimate(concurrency=data["estimate"]["concurrency"]),
        series_check_raw=copy.deepcopy(sc),
    )


def load_planner_config(path: Path | None = None) -> PlannerConfig:
    source = path or PLANNER_CONFIG_PATH
    try:
        data = yaml.safe_load(source.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError) as exc:
        raise ValueError(f"{source}: {exc}") from exc
    return parse_planner_config(data)


@functools.lru_cache
def get_planner_config() -> PlannerConfig:
    return load_planner_config()
