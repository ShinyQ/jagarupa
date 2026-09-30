"""CH-016 key elements survive platform crops.

Each crop id in a pack's `platformCrops` names a platform display rule; the surviving region is
simulated in normalized canvas coordinates and every headline, price, logo and legal box of the
layout must stay inside it."""

from __future__ import annotations

from collections.abc import Callable

from app.channels.checks._base import (
    Env,
    Outcome,
    failed,
    inside,
    missing,
    passed,
    union_box,
)

KEY_ROLES = frozenset(
    {"headline", "price", "logo", "disclaimer", "registration", "ai_label", "halal_mark", "footer"}
)


def centre_ratio(target: float) -> Callable[[Env], list[float]]:
    """Largest centred window with aspect `target` (width / height)."""

    def region(env: Env) -> list[float]:
        canvas = env.subject.width / env.subject.height
        if canvas > target:
            w = target / canvas
            return [(1 - w) / 2, 0.0, w, 1.0]
        h = canvas / target
        return [0.0, (1 - h) / 2, 1.0, h]

    return region


def centre_fraction(fraction: float) -> Callable[[Env], list[float]]:
    def region(env: Env) -> list[float]:
        del env
        m = (1 - fraction) / 2
        return [m, m, fraction, fraction]

    return region


def story_ui(env: Env) -> list[float]:
    """Story and status UI covers the pack's top and bottom safe-zone bands."""
    zone, h = env.pack.safeZone, env.pack.height
    return [0.0, zone.top / h, 1.0, 1 - (zone.top + zone.bottom) / h]


CROPS: dict[str, Callable[[Env], list[float]]] = {
    "ig_grid_3x4": centre_ratio(3 / 4),
    "reel_feed_1x1": centre_ratio(1.0),
    "meta_catalog_80": centre_fraction(0.8),
    "story_ui_meta": story_ui,
    "story_ui_tiktok": story_ui,
    "story_ui_wa": story_ui,
}


def ch016(env: Env) -> Outcome:
    s = env.subject
    if s.layout is None:
        return missing("input_missing")
    keys = [i for i in s.layout if i.get("role") in KEY_ROLES and i.get("box")]
    crops = [c for c in env.pack.platformCrops if c in CROPS]
    expected = "key elements inside " + ", ".join(crops)
    for crop in crops:
        rect = CROPS[crop](env)
        cut = [i for i in keys if not inside(list(i["box"]), rect)]
        if cut:
            roles = ", ".join(sorted({str(i["role"]) for i in cut}))
            return failed(
                expected[:120],
                f"{crop}: {roles}"[:120],
                union_box([i["box"] for i in cut]),
                crop=crop,
            )
    return passed(expected[:120], f"{len(keys)} element(s) kept")


EVALUATORS = {"CH-016": ch016}
