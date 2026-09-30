"""CH-007 background band statistics, CH-008 product fill and the exposure part of CH-022 (the
people and whole-dish part is delegated to vision)."""

from __future__ import annotations

import numpy as np

from app.channels.checks._base import (
    Env,
    Outcome,
    failed,
    fmt,
    missing,
    passed,
    product_box,
    rgb,
    srgb_to_lab,
)


def border_band(pixels: np.ndarray, band_pct: float) -> np.ndarray:
    """(N, 3) pixels of the outer band (`band_pct` percent of each edge)."""
    h, w = pixels.shape[:2]
    by, bx = max(1, round(h * band_pct / 100)), max(1, round(w * band_pct / 100))
    mask = np.zeros((h, w), dtype=bool)
    mask[:by], mask[h - by :], mask[:, :bx], mask[:, w - bx :] = True, True, True, True
    return pixels[mask].astype(np.float64)


def ch007(env: Env) -> Outcome:
    pixels = rgb(env.subject)
    if pixels is None:
        return missing("input_missing")
    prm = env.params
    band = border_band(pixels, float(prm["bandPct"]))
    mean, std = band.mean(axis=0), band.std(axis=0)
    actual = f"mean {fmt(float(mean.min()))}, std {fmt(float(std.max()))}"
    if env.pack.backgroundRule == "pure_white_ffffff":
        lo, smax = float(prm["pureWhiteMean"]), float(prm["pureWhiteStd"])
        expected = f"band mean >= {fmt(lo)}, std <= {fmt(smax)}"
        if mean.min() >= lo and std.max() <= smax:
            return passed(expected, actual)
        return failed(expected, actual, kind="pure_white")
    # white_or_plain_neutral: plain (low spread) and neutral (low chroma, same tolerance).
    smax = float(prm["neutralStd"])
    chroma = float((band.max(axis=1) - band.min(axis=1)).mean())
    expected = f"band std <= {fmt(smax)}, chroma <= {fmt(smax)}"
    actual = f"{actual}, chroma {fmt(chroma)}"
    if std.max() <= smax and chroma <= smax:
        return passed(expected, actual)
    return failed(expected, actual, kind="plain_neutral")


def ch008(env: Env) -> Outcome:
    fill = env.pack.productFillPct
    box = product_box(env.subject)
    if box is None or fill is None:
        return missing("input_missing")
    lo, hi = fill
    # Long-side frame fill: the product's longer normalized edge, so tall and wide products
    # with a white margin can meet the range (same definition as the Mode A packshot).
    pct = 100 * max(box[2], box[3])
    expected, actual = f"long-side fill {fmt(lo)}..{fmt(hi)}%", f"{pct:.1f}%"
    if lo - 0.05 <= pct <= hi + 0.05:  # box rounding
        return passed(expected, actual)
    return failed(expected, actual, [min(max(v, 0.0), 1.0) for v in box])


def ch022(env: Env) -> Outcome:
    pixels = rgb(env.subject)
    if pixels is None:
        return missing("input_missing")
    max_l, max_clip = float(env.params["maxMeanL"]), float(env.params["maxClippedPct"])
    step = max(1, round((pixels.shape[0] * pixels.shape[1] / 250_000) ** 0.5))
    sample = pixels[::step, ::step]
    mean_l = float(srgb_to_lab(sample)[..., 0].mean())
    clipped = 100 * float((sample.min(axis=2) >= 255).mean())
    expected = f"mean L* <= {fmt(max_l)}, clipped <= {fmt(max_clip)}%"
    actual = f"mean L* {mean_l:.1f}, clipped {clipped:.1f}%"
    if mean_l > max_l or clipped > max_clip:
        return failed(expected, actual, kind="exposure")
    return passed(expected, actual)


EVALUATORS = {"CH-007": ch007, "CH-008": ch008, "CH-022": ch022}
