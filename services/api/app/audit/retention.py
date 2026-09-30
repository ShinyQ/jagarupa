"""Retention (research R16): one value for every tenant from `config/audit.yaml`."""

from __future__ import annotations

from datetime import datetime
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml

from app.core.ids import iso

CONFIG = Path(__file__).resolve().parents[2] / "config" / "audit.yaml"


@lru_cache
def audit_config() -> dict[str, Any]:
    with CONFIG.open(encoding="utf-8") as handle:
        data = yaml.safe_load(handle) or {}
    years = int(data.get("retentionYears") or 0)
    if years < 1:
        raise ValueError("audit.yaml retentionYears must be at least 1")
    return data


def retention_years() -> int:
    return int(audit_config()["retentionYears"])


def purge_enabled() -> bool:
    return bool((audit_config().get("purge") or {}).get("enabled", False))


def full_max_age_hours() -> int:
    return int((audit_config().get("verify") or {}).get("fullMaxAgeHours", 24))


def _parse(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def retain_until(created_at: str) -> str:
    created = _parse(created_at)
    years = retention_years()
    try:
        until = created.replace(year=created.year + years)
    except ValueError:  # 29 February
        until = created.replace(year=created.year + years, day=28)
    return iso(until)
