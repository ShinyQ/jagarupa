"""Per-preset selection weights and the bounded reason chip update (FR-051, research R14).

Weights are shares that sum to 1. Every preset keeps at least `floor` (10%) and the brand default
preset is always present. Storage and concurrency live in `preferences.py`; this module is math
only.
"""

from __future__ import annotations

from collections.abc import Iterable


def _renormalize(raw: dict[str, float], floor: float) -> dict[str, float]:
    """Scale to sum 1 while keeping every share at or above `floor` (water filling)."""
    if not raw:
        return {}
    floor = min(max(0.0, floor), 1.0 / len(raw))
    values = {k: max(0.0, float(v)) for k, v in raw.items()}
    pinned: set[str] = set()
    while True:
        free = [k for k in values if k not in pinned]
        budget = 1.0 - floor * len(pinned)
        total = sum(values[k] for k in free)
        if total <= 0:
            shares = {k: budget / len(free) for k in free} if free else {}
        else:
            shares = {k: values[k] / total * budget for k in free}
        low = {k for k, s in shares.items() if s < floor}
        if not low:
            break
        pinned |= low
    out = {k: floor for k in pinned}
    out.update(shares)
    return {k: round(out[k], 6) for k in raw}


def initial_weights(
    presets: Iterable[str], default: str, *, boost: float = 1.5, floor: float = 0.10
) -> dict[str, float]:
    """Equal weights, default preset boosted by `defaultBoost`, renormalized with the floor."""
    ids = list(dict.fromkeys(presets))
    if default and default not in ids:
        ids.insert(0, default)
    raw = {p: (boost if p == default else 1.0) for p in ids}
    return _renormalize(raw, floor)


def apply_chips(
    weights: dict[str, float],
    chips: list[tuple[str, str]],
    default: str,
    floor: float = 0.10,
    effects: dict[str, float] | None = None,
) -> dict[str, float]:
    """Multiply each chip's preset weight by the chip effect, then renormalize with the floor.

    Chips on presets outside `weights` and unknown chip ids are ignored (multiplier 1.0 chips are
    kept for 007 calibration by the caller, not here). The default preset is always kept.
    """
    effects = effects or {}
    raw = {k: float(v) for k, v in weights.items()}
    if default and default not in raw:
        raw[default] = floor
    for preset_id, chip_id in chips:
        if preset_id in raw:
            raw[preset_id] *= float(effects.get(chip_id, 1.0))
    return _renormalize(raw, floor)
