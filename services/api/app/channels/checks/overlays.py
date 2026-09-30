"""CH-005 text outside the product label, CH-006 added layers and borders, CH-014 text area and
CH-015 safe zone."""

from __future__ import annotations

import numpy as np

from app.channels.checks._base import (
    Env,
    Outcome,
    coverage,
    failed,
    fmt,
    inside,
    missing,
    overlay_boxes,
    passed,
    product_mask_array,
    rgb,
    text_boxes,
    union_box,
)


def ch005(env: Env) -> Outcome:
    s = env.subject
    boxes = text_boxes(s)
    if boxes is None:
        return missing("ocr_unavailable")
    limit = float(env.params["maxTextAreaPct"])
    pct = 100 * coverage(boxes, s.width, s.height, exclude=product_mask_array(s))
    expected, actual = f"text outside product <= {fmt(limit)}%", f"{pct:.2f}%"
    if pct > limit:
        return failed(expected, actual, union_box(boxes))
    return passed(expected, actual)


def ch006(env: Env) -> Outcome:
    s = env.subject
    layers = list(s.overlay_log) if s.overlay_log is not None else None
    if layers is None and s.layout is not None:
        layers = [str(i.get("role")) for i in overlay_boxes(s)]
    if layers:
        return failed("no added layers", ", ".join(sorted(set(layers)))[:120], kind="layer")
    pixels = rgb(s)
    if pixels is None:
        return missing("input_missing")
    sides = border_sides(pixels, int(env.params["borderPx"]), float(env.params["borderStdMax"]))
    # A frame shows on at least two sides; one uniform edge alone is usually sky or a wall.
    if len(sides) >= 2:
        return failed("no border or frame", f"uniform stripe: {', '.join(sides)}", kind="border")
    return passed("no added layers, no border", "none")


def border_sides(pixels: np.ndarray, px: int, std_max: float) -> list[str]:
    """Sides whose outer `px` stripe is uniform and differs from the stripe just inside it."""
    h, w = pixels.shape[:2]
    if px <= 0 or min(h, w) <= 4 * px:
        return []
    img = pixels.astype(np.float64)
    strips = {
        "top": (img[:px], img[px : 2 * px]),
        "bottom": (img[h - px :], img[h - 2 * px : h - px]),
        "left": (img[:, :px], img[:, px : 2 * px]),
        "right": (img[:, w - px :], img[:, w - 2 * px : w - px]),
    }
    found = []
    for side, (outer, inner) in strips.items():
        outer_px, inner_px = outer.reshape(-1, 3), inner.reshape(-1, 3)
        if outer_px.std(axis=0).max() > std_max:
            continue
        delta = np.abs(outer_px.mean(axis=0) - inner_px.mean(axis=0)).max()
        if inner_px.std(axis=0).max() > std_max or delta > std_max:
            found.append(side)
    return found


def ch014(env: Env) -> Outcome:
    s, p = env.subject, env.pack
    boxes = text_boxes(s)
    if boxes is None:
        return missing("ocr_unavailable")
    pct = 100 * coverage(boxes, s.width, s.height)
    expected, actual = f"text area <= {fmt(p.textMaxAreaPct)}%", f"{pct:.1f}%"
    if pct > p.textMaxAreaPct + 1e-6:
        return failed(expected, actual, union_box(boxes))
    return passed(expected, actual)


def safe_rect(env: Env) -> list[float]:
    s, p = env.subject, env.pack
    zone = p.safeZone.as_dict()
    for side, value in (s.safe_zone or {}).items():
        if side in zone:
            zone[side] = max(zone[side], int(value))
    w, h = p.width, p.height
    return [
        zone["left"] / w,
        zone["top"] / h,
        1 - (zone["left"] + zone["right"]) / w,
        1 - (zone["top"] + zone["bottom"]) / h,
    ]


def ch015(env: Env) -> Outcome:
    s = env.subject
    if s.layout is None:
        return missing("input_missing")
    rect = safe_rect(env)
    outside = [i for i in overlay_boxes(s) if not inside(list(i["box"]), rect)]
    expected = "overlays inside [" + ", ".join(f"{v:.3f}" for v in rect) + "]"
    if outside:
        roles = ", ".join(sorted({str(i.get("role")) for i in outside}))
        return failed(expected, f"outside: {roles}"[:120], union_box([i["box"] for i in outside]))
    return passed(expected, "all inside")


EVALUATORS = {"CH-005": ch005, "CH-006": ch006, "CH-014": ch014, "CH-015": ch015}
