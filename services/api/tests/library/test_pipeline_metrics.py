"""Code metrics and retake tip selection (no Azure, deterministic)."""

from __future__ import annotations

import re

import numpy as np
from PIL import Image, ImageFilter

from app.core.config import SERVICE_ROOT
from app.library.config import load_library_config
from app.library.models import Cutout
from app.library.pipeline import metrics
from app.library.pipeline.segment import check_mask

CONFIG = load_library_config(str(SERVICE_ROOT / "config" / "library.yaml"))


def _textured(size=(1600, 1200), scale: float = 1.0, offset: float = 0.0) -> Image.Image:
    rng = np.random.default_rng(3)
    base = rng.integers(0, 256, size=(size[1] // 8, size[0] // 8, 3), dtype=np.uint8)
    img = Image.fromarray(base).resize(size, Image.Resampling.NEAREST)
    arr = np.asarray(img, dtype=np.float64) * scale + offset
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def test_blur_orders_sharp_above_blurred():
    sharp = _textured()
    blurred = sharp.filter(ImageFilter.GaussianBlur(12))
    q = CONFIG.quality
    sharp_score = metrics.blur_score(metrics.laplacian_variance(sharp), q)
    blurred_score = metrics.blur_score(metrics.laplacian_variance(blurred), q)
    assert sharp_score > blurred_score
    assert blurred_score < 40


def test_dark_image_gets_dark_tip_and_is_not_good():
    dark = _textured(scale=0.12)
    score, flags, lum = metrics.exposure(dark, CONFIG.quality)
    assert "dark" in flags and lum < CONFIG.quality.exposure.darkMean
    subs = {
        "blur": metrics.blur_score(metrics.laplacian_variance(dark), CONFIG.quality),
        "exposure": score,
        "resolution": metrics.resolution_score(dark.size, CONFIG.quality),
        "framing": CONFIG.quality.framingDefault,
    }
    band = CONFIG.quality.band(metrics.combine(CONFIG.quality, subs))
    assert band != "good"
    tips = metrics.select_tips(CONFIG, band=band, subs=subs, exposure_flags=flags, luminance=lum)
    assert "RT-DARK" in tips


def test_dominant_colors_format_and_ratios():
    img = Image.new("RGB", (400, 300), (3, 126, 197))
    img.paste((114, 190, 70), (0, 0, 200, 300))
    colors = metrics.dominant_colors(img, k=5)
    assert 1 <= len(colors) <= 5
    assert all(re.fullmatch(r"#[0-9A-F]{6}", c.hex) for c in colors)
    assert abs(sum(c.ratio for c in colors) - 1.0) < 0.01
    assert {c.hex for c in colors} == {"#037EC5", "#72BE46"}


def test_dominant_colors_masked_by_alpha():
    img = Image.new("RGB", (200, 200), (255, 255, 255))
    img.paste((200, 40, 30), (50, 50, 150, 150))
    alpha = Image.new("L", (200, 200), 0)
    alpha.paste(255, (50, 50, 150, 150))
    colors = metrics.dominant_colors(img, alpha=alpha)
    assert [c.hex for c in colors] == ["#C8281E"]


def test_tip_selection_is_capped_ordered_and_good_has_none():
    subs = {"blur": 10, "exposure": 20, "resolution": 10, "framing": 30}
    tips = metrics.select_tips(
        CONFIG,
        band="poor",
        subs=subs,
        exposure_flags=["backlit"],
        framing_issues=["glare", "cluttered"],
        cutout_reasons=["touches_edge"],
        model_tips=["RT-TEXT", "RT-TILT"],
    )
    order = CONFIG.retakeTips.ids
    assert len(tips) == 3
    assert tips == sorted(tips, key=order.index)
    assert tips == ["RT-BLUR", "RT-BACKLIT", "RT-LOWRES"]
    assert metrics.select_tips(CONFIG, band="good", subs=subs, model_tips=["RT-BLUR"]) == []
    # fair or poor always carries at least one tip.
    fallback = metrics.select_tips(
        CONFIG, band="fair", subs={"blur": 90, "exposure": 90, "resolution": 90, "framing": 45}
    )
    assert fallback == ["RT-CLUTTER"]


def test_framing_uses_cutout_and_model():
    cutout = Cutout(status="needs_review", reasons=["touches_edge"], foregroundRatio=0.4)
    assert metrics.framing_score(CONFIG.quality, 80, cutout) == 75
    assert metrics.framing_score(CONFIG.quality, None, Cutout()) == CONFIG.quality.framingDefault


def test_phash_is_16_hex_and_distance():
    a = metrics.phash(_textured())
    b = metrics.phash(_textured().filter(ImageFilter.GaussianBlur(1)))
    assert re.fullmatch(r"[0-9a-f]{16}", a)
    assert metrics.phash_distance(a, a) == 0 and metrics.phash_distance(a, b) <= 10


def test_cutout_checks_reason_codes():
    cfg = CONFIG.cutout
    ok = Image.new("L", (400, 400), 0)
    ok.paste(255, (100, 100, 300, 320))
    ratio, bbox, reasons = check_mask(ok, cfg)
    assert reasons == [] and 0.2 < ratio < 0.35
    assert np.allclose(bbox, [0.25, 0.25, 0.5, 0.55], atol=0.01)

    two = Image.new("L", (400, 400), 0)
    two.paste(255, (20, 20, 150, 150))
    two.paste(255, (250, 250, 380, 380))
    assert "multiple_objects" in check_mask(two, cfg)[2]

    tiny = Image.new("L", (400, 400), 0)
    tiny.paste(255, (190, 190, 210, 210))
    assert "fg_too_small" in check_mask(tiny, cfg)[2]

    corner = Image.new("L", (400, 400), 0)
    corner.paste(255, (0, 0, 250, 250))
    assert "touches_edge" in check_mask(corner, cfg)[2]

    ring = Image.new("L", (400, 400), 0)
    ring.paste(255, (80, 80, 320, 320))
    ring.paste(0, (150, 150, 250, 250))
    assert "holes" in check_mask(ring, cfg)[2]
