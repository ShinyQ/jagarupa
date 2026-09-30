"""Percentile and rate helpers (T018, research R7, FR-013)."""

from __future__ import annotations

import math
from collections.abc import Iterable
from typing import Any

from app.health.models import MetricValue


def nearest_rank(values: Iterable[float], pct: float) -> float | None:
    """Nearest-rank percentile (p50, p90, p95) of an in-memory sample."""
    ordered = sorted(v for v in values if v is not None)
    if not ordered:
        return None
    rank = max(1, math.ceil(pct / 100 * len(ordered)))
    return ordered[min(rank, len(ordered)) - 1]


def int_or_none(value: float | None) -> int | None:
    return None if value is None else int(round(value))


def rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 4) if denominator else None


def mean(values: Iterable[float | None]) -> float | None:
    got = [float(v) for v in values if v is not None]
    return round(sum(got) / len(got), 4) if got else None


def rounded(value: float | None, digits: int = 4) -> float | None:
    return None if value is None else round(value, digits)


def metric(
    metric_id: str,
    value: float | None,
    n: int,
    previous: float | None,
    unit: str,
    *,
    small_n: int,
    rate_like: bool = True,
    target: float | None = None,
    higher_is_better: bool = True,
) -> MetricValue:
    """One summary value with n, previous period and delta. Rates below `small_n` get the small-n
    flag and no delta (FR-013); counts and money always show a delta."""
    small = rate_like and n < small_n
    delta = None
    if not small and value is not None and previous is not None:
        delta = round(value - previous, 4)
    met: bool | None = None
    if target is not None and value is not None and not small:
        met = value >= target if higher_is_better else value <= target
    return MetricValue(
        metricId=metric_id,  # type: ignore[arg-type]
        value=rounded(value),
        n=max(0, int(n)),
        previous=rounded(previous),
        delta=delta,
        unit=unit,  # type: ignore[arg-type]
        smallN=small,
        target=target,
        targetMet=met,
    )


def top_counts(counts: dict[str, int], limit: int = 5) -> list[dict[str, Any]]:
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    return [{"key": k, "count": v} for k, v in ordered[:limit]]
