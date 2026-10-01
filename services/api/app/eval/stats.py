"""Statistics for eval summaries and preference studies (feature 016, research R9, R10).
Pure functions: nearest-rank percentiles, Cohen's kappa with null guards, Wilson 95% interval and
Bradley-Terry strengths (MM iterations)."""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence

Z95 = 1.959963984540054


def percentile(values: Iterable[float], p: float) -> float | None:
    """Nearest-rank percentile (p in 0..100); None without values."""
    ordered = sorted(values)
    if not ordered:
        return None
    rank = max(1, math.ceil(p / 100 * len(ordered)))
    return ordered[min(rank, len(ordered)) - 1]


def mean(values: Iterable[float]) -> float | None:
    items = list(values)
    return sum(items) / len(items) if items else None


def share(hits: int, total: int) -> float | None:
    return hits / total if total else None


def cohen_kappa(
    pairs: Sequence[tuple[bool, bool]], min_n: int = 5
) -> tuple[float | None, float | None, int]:
    """(kappa, raw agreement, n) of two binary raters. Kappa is None when n < `min_n` or either
    rater used a single class; raw agreement is None only without pairs."""
    n = len(pairs)
    if n == 0:
        return None, None, 0
    agree = sum(1 for a, b in pairs if a == b)
    raw = agree / n
    a_yes = sum(1 for a, _ in pairs if a) / n
    b_yes = sum(1 for _, b in pairs if b) / n
    if n < min_n or a_yes in (0.0, 1.0) or b_yes in (0.0, 1.0):
        return None, raw, n
    expected = a_yes * b_yes + (1 - a_yes) * (1 - b_yes)
    if expected >= 1.0:
        return None, raw, n
    return (raw - expected) / (1 - expected), raw, n


def wilson(wins: int, n: int, z: float = Z95) -> tuple[float | None, float | None, float | None]:
    """(rate, low, high) Wilson score interval; all None when n is 0."""
    if n <= 0:
        return None, None, None
    p = wins / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return p, max(0.0, centre - half), min(1.0, centre + half)


def bradley_terry(
    wins: dict[tuple[str, str], int], items: Sequence[str], iterations: int = 200
) -> dict[str, float]:
    """Strengths normalized to sum 1 (Hunter 2004 MM); `wins[(a, b)]` = times a beat b."""
    strength = dict.fromkeys(items, 1.0)
    for _ in range(iterations):
        updated: dict[str, float] = {}
        for i in items:
            won = sum(wins.get((i, j), 0) for j in items if j != i)
            denom = 0.0
            for j in items:
                if j == i:
                    continue
                games = wins.get((i, j), 0) + wins.get((j, i), 0)
                if games:
                    denom += games / (strength[i] + strength[j])
            updated[i] = won / denom if denom and won else 1e-9
        total = sum(updated.values()) or 1.0
        strength = {k: v / total for k, v in updated.items()}
    return strength
