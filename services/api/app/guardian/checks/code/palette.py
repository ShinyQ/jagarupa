"""Brand palette checks (feature 007, research R3): BRD-PAL-01 palette share and BRD-PAL-02
forbidden color areas. Deterministic nearest-palette assignment on a 256 px downscale, no
k-means."""

from __future__ import annotations

import numpy as np
from skimage.color import deltaE_ciede2000

from app.brand.color import hex_to_lab
from app.guardian.checks.base import CheckContext, CheckFn, CheckOutcome, Params, outcome
from app.guardian.checks.code._img import downscale, mask_bbox, r4, to_lab

_SIDE = 256


def _lab_small(cx: CheckContext) -> np.ndarray:
    return to_lab(downscale(cx.image, _SIDE))


def _delta(lab: np.ndarray, hex_value: str) -> np.ndarray:
    ref = np.asarray(hex_to_lab(hex_value), dtype=np.float64)
    return deltaE_ciede2000(lab, np.broadcast_to(ref, lab.shape))


def palette_share(cx: CheckContext, params: Params) -> CheckOutcome:
    colors = [c for c in cx.palette_hex if c]
    if not colors:
        return outcome("BRD-PAL-01", "skipped")
    lab = _lab_small(cx)
    try:
        nearest = np.min(np.stack([_delta(lab, c) for c in colors]), axis=0)
    except ValueError:
        return outcome("BRD-PAL-01", "unavailable")
    share = float(np.mean(nearest <= float(params.get("deltaE", 12))))
    status = "fail" if share < float(params.get("minShare", 0.2)) else "pass"
    return outcome(
        "BRD-PAL-01",
        status,
        metrics={"paletteShare": r4(share)},
        params={"sharePct": round(share * 100, 1)},
    )


def forbidden_area(cx: CheckContext, params: Params) -> CheckOutcome:
    items = [f for f in cx.forbidden if isinstance(f, dict) and f.get("hex")]
    if not items:
        return outcome("BRD-PAL-02", "skipped")
    lab = _lab_small(cx)
    worst: tuple[float, str, np.ndarray] | None = None
    failed = False
    for item in items:
        try:
            delta = _delta(lab, str(item["hex"]))
        except ValueError:
            continue
        de = float(item.get("delta_e") or params.get("defaultDeltaE", 20))
        max_pct = float(item.get("max_area_pct") or params.get("defaultMaxAreaPct", 1))
        mask = delta <= de
        area_pct = float(mask.mean() * 100.0)
        over = area_pct > max_pct
        name = str(item.get("name") or item["hex"])
        # Worst offender first by failing, then by area.
        if worst is None or (over and not failed) or (over == failed and area_pct > worst[0]):
            worst = (area_pct, name, mask)
        failed = failed or over
    if worst is None:
        return outcome("BRD-PAL-02", "unavailable")
    area_pct, name, mask = worst
    return outcome(
        "BRD-PAL-02",
        "fail" if failed else "pass",
        metrics={"areaPct": r4(area_pct)},
        params={"areaPct": round(area_pct, 1), "color": name},
        region=mask_bbox(mask) if failed else None,
    )


CHECKS: dict[str, CheckFn] = {"BRD-PAL-01": palette_share, "BRD-PAL-02": forbidden_area}
