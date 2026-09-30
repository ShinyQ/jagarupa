"""Planner config (014, data-model section 10): `config/planner.yaml` loads with the documented
defaults and invalid values are rejected."""

from __future__ import annotations

import copy

import pytest
import yaml

from app.planner.config import (
    PLANNER_CONFIG_PATH,
    get_planner_config,
    load_planner_config,
    parse_planner_config,
)


@pytest.fixture(scope="module")
def raw() -> dict:
    return yaml.safe_load(PLANNER_CONFIG_PATH.read_text(encoding="utf-8"))


def test_defaults():
    cfg = load_planner_config()
    lim = cfg.limits
    assert (
        lim.max_items_per_plan,
        lim.max_active_plans,
        lim.max_months,
        lim.view_months_ahead,
        lim.max_custom_moments,
        lim.custom_range_max_days,
    ) == (24, 3, 3, 12, 10, 14)
    assert (cfg.demo.max_items_per_plan, cfg.demo.max_active_plans) == (3, 1)
    d = cfg.dispatch
    assert (d.tick_seconds, d.global_max_inflight, d.claim_stale_ticks, d.max_retries) == (
        60,
        1,
        2,
        1,
    )
    assert d.retryable_reasons == (
        "SYSTEM_RESTART",
        "IMAGE_ENGINE_ERROR",
        "IMAGE_QUOTA_EXHAUSTED",
    )
    assert (cfg.schedule.approval_buffer_days, cfg.schedule.typical_item_minutes) == (2, 4)
    r = cfg.reminders
    assert (r.moment_upcoming_days, r.items_waiting_days, r.not_before_local_hour) == (14, 3, 8)
    s = cfg.series_check
    assert (s.target, s.min_items) == (70, 2)
    assert (s.weights.preset, s.weights.palette, s.weights.brightness, s.weights.contrast) == (
        0.3,
        0.35,
        0.2,
        0.15,
    )
    assert (s.caps.palette_delta_e, s.caps.brightness, s.caps.contrast) == (25, 20, 15)
    assert (s.near_duplicate.cosine_min, s.near_duplicate.phash_max) == (0.92, 10)
    assert cfg.estimate.concurrency == 6
    assert cfg.series_check_raw == {
        "target": 70,
        "minItems": 2,
        "weights": {"preset": 0.3, "palette": 0.35, "brightness": 0.2, "contrast": 0.15},
        "caps": {"paletteDeltaE": 25, "brightness": 20, "contrast": 15},
        "nearDuplicate": {"cosineMin": 0.92, "phashMax": 10},
    }
    assert get_planner_config() is get_planner_config()


def _set(data: dict, path: str, value) -> dict:
    out = copy.deepcopy(data)
    node = out
    *parents, leaf = path.split(".")
    for part in parents:
        node = node[part]
    node[leaf] = value
    return out


@pytest.mark.parametrize(
    ("path", "value"),
    [
        ("seriesCheck.weights.palette", 0.5),
        ("dispatch.globalMaxInflight", 0),
        ("limits.maxItemsPerPlan", -1),
        ("demo.maxItemsPerPlan", 99),
        ("reminders.notBeforeLocalHour", 24),
        ("estimate.concurrency", "6"),
        ("dispatch.retryableReasons", ["SYSTEM_RESTART", "SYSTEM_RESTART"]),
        ("limits.extra", 1),
    ],
)
def test_invalid_rejected(raw, path, value):
    with pytest.raises(ValueError):
        parse_planner_config(_set(raw, path, value))
