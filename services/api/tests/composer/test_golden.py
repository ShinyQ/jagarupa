"""Composer golden suite (T031, T032, T037, T055, T058): exact sizes, caps, safe zones, contrast,
exact strings, metadata read-back, Mode A background and fill, food lineage, text edge cases, post
fixes and determinism. Pure code, no Azure."""

from __future__ import annotations

import hashlib
import io
from datetime import date, timedelta

import numpy as np
import pytest
from PIL import Image

from app.channels.catalog import catalog
from app.composer import postfix
from app.composer.config import composer_config, layouts, post_fix_ops
from app.composer.marks import halal_valid
from app.composer.planner import Fixes, compose_channel
from tests.composer import fixtures

CAT = catalog()
CFG = composer_config()
LAYOUTS = layouts()
LEGAL = ("registration", "ai_label", "disclaimer")


def run(channel: str, src=None, fixes: Fixes | None = None):
    return compose_channel(
        CAT.get(channel),
        src or fixtures.sources(),
        catalog=CAT,
        cfg=CFG,
        layouts=LAYOUTS,
        fixes=fixes,
    )


def inside(box: list[float], zone: dict[str, int], size: tuple[int, int]) -> bool:
    w, h = size
    x, y, bw, bh = box
    return (
        x * w >= zone["left"] - 1
        and y * h >= zone["top"] - 1
        and (x + bw) * w <= w - zone["right"] + 1
        and (y + bh) * h <= h - zone["bottom"] + 1
    )


@pytest.mark.parametrize("channel", ["ig_feed_4x5", "wa_status_9x16", "ig_feed_1x1", "tts_gallery"])
def test_social_assets(channel):
    pack = CAT.get(channel)
    out = run(channel)
    assert out.status == "composed", out.findings
    data = out.encoded.data
    assert len(data) <= CAT.cap_kb(pack) * 1024
    with Image.open(io.BytesIO(data)) as im:
        assert im.size == pack.size and im.format == "JPEG"
        assert not im.getexif().get_ifd(0x8825)
    assert out.encoded.metadata["digitalSourceType"] == "compositeSynthetic"
    texts = {b["role"]: b.get("text") for b in out.layout}
    skipped = {s["element"]: s["reason"] for s in out.skipped}
    # Overlays never cover the product: with this fixture the square crop leaves no free band
    # wide enough for the price, which is then skipped instead of drawn over the product.
    assert texts.get("price") == "Rp25.000" or skipped.get("price") == "product_clearance"
    assert texts["registration"] == "P-IRT No. 2133201011234"
    assert texts["ai_label"] == "Dibuat dengan AI"
    for box in out.layout:
        if box["role"] == "product":
            continue
        assert inside(box["box"], out.zone, pack.size), (channel, box)
        if box["role"] in LEGAL:
            assert box["contrast"] >= 4.5
            assert box["fontPx"] >= CAT.legal_min_px(pack)
    ops = out.operations
    assert ops.index("lut") < ops.index("vignette") < ops.index("sharpen") < ops.index("grain")
    assert ops.index("grain") < ops.index("typeset")


def test_deterministic_pixels():
    a, b = run("ig_feed_4x5"), run("ig_feed_4x5")
    assert hashlib.sha256(a.encoded.data).digest() == hashlib.sha256(b.encoded.data).digest()
    assert a.layout == b.layout


def test_story_union_zone_when_several_story_channels():
    zones = [CAT.get(c).safeZone.as_dict() for c in ("ig_story_9x16", "wa_status_9x16")]
    out = run("wa_status_9x16", fixtures.sources(shared_zones={"story": zones}))
    assert out.zone["bottom"] == 672 and out.zone["top"] == 269


@pytest.mark.parametrize(
    "channel,size", [("shopee_main", (1200, 1200)), ("google_product", (1500, 1500))]
)
def test_mode_a_packshot(channel, size):
    pack = CAT.get(channel)
    out = run(channel, fixtures.sources(cutout=fixtures.cutout((1000, 1300))))
    assert out.status == "composed"
    assert out.image.size == size
    assert out.overlay_log == [] and [b["role"] for b in out.layout] == ["product"]
    assert out.encoded.metadata["digitalSourceType"] == "none"
    arr = np.asarray(out.image, dtype=np.float64)
    band = max(1, round(0.05 * size[0]))
    border = np.concatenate([arr[:band].reshape(-1, 3), arr[-band:].reshape(-1, 3)])
    assert border.mean() >= 250 and border.std() <= 3
    fill = 100 * max(out.product_box[2], out.product_box[3])
    lo, hi = pack.productFillPct
    assert lo - 1 <= fill <= hi + 1
    assert {s["element"] for s in out.skipped} >= {"headline", "price", "logo", "halal_mark"}


@pytest.mark.parametrize(
    "channel,cap_kb", [("shopeefood_menu", 300), ("gofood_menu", 500), ("grabfood_menu", 200)]
)
def test_food_real_photo_only(channel, cap_kb):
    pack = CAT.get(channel)
    out = run(channel)
    assert out.status == "composed", out.findings
    assert out.image.size == pack.size and len(out.encoded.data) <= cap_kb * 1024
    allowed = set(CAT.checks["CH-019"].params["allowedOperations"])
    assert set(out.operations) <= allowed
    assert out.encoded.metadata["digitalSourceType"] == "none"


def test_food_source_too_small():
    small = fixtures.photo_bytes((400, 300))
    out = run("gofood_menu", fixtures.sources(real_photo=small))
    assert out.status == "missing" and out.missing_reason == "source_too_small"


def test_no_compatible_master():
    out = run("shopee_banner", fixtures.sources(master=fixtures.master((1024, 1280))))
    assert out.status == "missing" and out.missing_reason == "no_compatible_master"


def test_headline_overflow_is_flagged_not_truncated():
    long = " ".join(["Keripik pedas renyah gurih"] * 8)
    out = run("ig_feed_4x5", fixtures.sources(items=fixtures.items(long)))
    headline = next(b for b in out.layout if b["role"] == "headline")
    assert headline["text"] == long
    assert any(f["ruleId"] == "CMP-TXT-01" for f in out.findings)


def test_emoji_stripped_from_image_text():
    out = run("ig_feed_4x5", fixtures.sources(items=fixtures.items("Pedasnya nampol \U0001f336")))
    headline = next(b for b in out.layout if b["role"] == "headline")
    assert headline["text"] == "Pedasnya nampol"


def test_halal_certificate_validity_on_composition_date():
    today = date.today()
    assert halal_valid({"status": "valid", "expiresAt": str(today + timedelta(days=1))}, today)
    assert not halal_valid({"status": "valid", "expiresAt": str(today - timedelta(days=1))}, today)
    assert not halal_valid({"status": "none"}, today)
    out = run(
        "ig_feed_4x5",
        fixtures.sources(halal_mark=None, halal_skip_reason="certificate_expired"),
    )
    assert {"element": "halal_mark", "reason": "certificate_expired"} in out.skipped
    assert not any(m["type"] == "halal_mark" for m in out.marks)


def test_post_fix_catalog_and_unmapped_ids():
    findings = [{"ruleId": "SLP-C02"}, {"ruleId": "SLP-C06"}, {"ruleId": "XYZ-99"}]
    plan = postfix.plan(findings, post_fix_ops())
    assert plan.not_applied == ["XYZ-99"]
    master, ops, skipped = postfix.apply_master(
        fixtures.master(), plan.master_ops, cutout=None, product_box=None
    )
    assert ops == ["saturation_pullback"] and skipped == []
    fixes = postfix.channel_fixes(plan.channel_ops, mode="generate", fill_range=None)
    assert fixes.grain_factor > 1 and "SLP-C06" in fixes.applied
    base = run("ig_feed_4x5")
    fixed = run("ig_feed_4x5", fixtures.sources(master=master, master_ops=ops), fixes)
    assert fixed.encoded.content_hash != base.encoded.content_hash
    assert "saturation_pullback" in fixed.operations
    assert base.encoded.content_hash == run("ig_feed_4x5").encoded.content_hash


def test_repaste_cutout_and_footer_strip():
    plan = postfix.plan([{"ruleId": "PROD-01"}, {"ruleId": "AI-01"}], post_fix_ops())
    master, ops, _ = postfix.apply_master(
        fixtures.master(),
        plan.master_ops,
        cutout=fixtures.cutout(),
        product_box=(0.3, 0.45, 0.4, 0.3),
    )
    assert ops == ["repaste_cutout"]
    fixes = postfix.channel_fixes(plan.channel_ops, mode="generate", fill_range=None)
    assert fixes.force_footer
    out = run("ig_feed_4x5", fixtures.sources(master=master), fixes)
    legal = [b for b in out.layout if b["role"] in LEGAL]
    assert legal and all(b.get("plateColor") for b in legal)


@pytest.mark.parametrize("channel", ["shopee_main", "ig_feed_4x5", "wa_status_9x16", "gofood_menu"])
def test_preflight_code_checks_pass(channel):
    """FR-038: the Composer's own output passes the code-decided CH checks it pre-flights."""
    from app.channels.checks import evaluate
    from app.channels.checks.subject import CheckSubject

    pack = CAT.get(channel)
    out = run(channel, fixtures.sources(cutout=fixtures.cutout((1000, 1300))))
    subject = CheckSubject(
        width=pack.width,
        height=pack.height,
        bytes=len(out.encoded.data),
        format=out.encoded.format,
        data=out.encoded.data,
        image=out.image,
        layout=out.layout,
        overlay_log=out.overlay_log,
        product_box=out.product_box,
        product_mask=out.mask,
        cutout_reference=out.cutout_reference,
        lineage={
            "operations": out.operations,
            "rawGenerationIds": ["gen-01GOLDEN"] if out.mode == "generate" else [],
        },
        generation_mode=out.mode,
        metadata=out.encoded.metadata,
        source_upscale=out.source_upscale,
        quality_used=out.encoded.quality,
        ai_label_present=True,
        safe_zone=out.zone,
    )
    failed = [r.ruleId for r in evaluate(CAT, pack, subject, only_code=True) if r.status == "fail"]
    assert not failed, failed
