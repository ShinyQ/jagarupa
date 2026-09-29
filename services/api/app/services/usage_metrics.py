"""Shared helpers for the usage-backed domains (logs, analytics, users, models).

Pure functions over ``chat_usage`` documents — no I/O. The routers fetch rows
from ``UsageRepository`` and use these to derive cost and time windows.
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.core.config import Settings

_RANGE_DAYS = {"7d": 7, "30d": 30, "90d": 90}


def time_range_cutoff(time_range: str) -> str:
    """ISO timestamp N days ago for a UI time range (defaults to 30 days)."""
    days = _RANGE_DAYS.get(time_range, 30)
    return (datetime.now(UTC) - timedelta(days=days)).isoformat()


def estimate_cost(total_tokens: int, settings: Settings) -> float:
    """Estimate $ cost from tokens using the configured blended rate (0 by default)."""
    return round((total_tokens / 1000.0) * settings.usage_cost_per_1k_tokens, 6)
