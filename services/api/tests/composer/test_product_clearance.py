"""Product clearance of the layout engine (research R8 note 2026-10-04) and the per-file scope of
required disclaimers in the final gate handoff. Pure code, no Azure.

Regressions: run r-01M42RAZGT4X8QHY04V9TAEAVS (wa_status_9x16) drew the headline plate over the
pouch top and the CTA plate across its base, and run r-01M42RC46CH2HB53V9V4Z9659R (ig_feed_4x5)
drew the CTA plate over the jar, failing SLP-C09 at the final gate; both runs required the AI
label on the shopee_main packshot."""

from __future__ import annotations

import pytest

from app.channels.catalog import catalog
from app.composer import handoff
from app.composer.config import composer_config, layouts
from app.composer.layout import TextItem, compose_overlays
from app.composer.planner import compose_channel
from tests.composer import fixtures

CAT = catalog()
CFG = composer_config()
LAYOUTS = layouts()
LIVE_PRODUCT = (0.262, 0.1552, 0.5648, 0.5443)
HEADLINE = "Keripik singkong pedas buat momen Harbolnas"
CTA = "Kak, cek produknya di Shopee atau tanya lewat WA, ya."


def _overlap(a: list[float], b: list[float] | tuple[float, ...]) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


def _with_plate(box: dict, size: tuple[int, int]) -> list[float]:
    """Text box grown by the largest plate padding the layout engine may draw."""
    w, h = size
    pad = 0.35 * float(box.get("fontPx") or 0)
    x, y, bw, bh = box["box"]
    return [x - pad / w, y - pad / 2 / h, bw + 2 * pad / w, bh + pad / h]


def _items() -> list[TextItem]:
    return [
        TextItem("headline", HEADLINE),
        TextItem("cta", CTA),
        TextItem("ai_label", "Dibuat dengan AI", "AI-01"),
    ]


@pytest.mark.parametrize(
    ("channel", "master", "product"),
    [
        # r-01M42RAZGT4X8QHY04V9TAEAVS: pouch in the story headline and CTA slots
        ("wa_status_9x16", (1080, 1920), LIVE_PRODUCT),
        # r-01M42RC46CH2HB53V9V4Z9659R: sambal jar filling the 4:5 feed below the logo
        ("ig_feed_4x5", (1080, 1350), (0.2963, 0.2215, 0.6954, 0.6237)),
    ],
)
def test_live_layouts_keep_text_and_logo_off_the_product(channel, master, product):
    src = fixtures.sources(
        master=fixtures.master(master),
        product_box=product,
        items=_items(),
        halal_mark=None,
    )
    pack = CAT.get(channel)
    out = compose_channel(pack, src, catalog=CAT, cfg=CFG, layouts=LAYOUTS)
    assert out.status == "composed", out.findings
    product = out.product_box
    roles = {b["role"]: b for b in out.layout}
    assert {"headline", "cta", "ai_label", "logo"} <= set(roles)
    assert roles["headline"]["fontPx"] >= CAT.headline_min_px(pack)
    for box in out.layout:
        if box["role"] == "product":
            continue
        footprint = _with_plate(box, pack.size) if box.get("text") else box["box"]
        assert not _overlap(footprint, product), box
    assert not any(s["reason"] == "product_clearance" for s in out.skipped)


def _overlays(product_box, items=None, **kw):
    photo = fixtures.master((1080, 1920))
    template = LAYOUTS.template("story")
    return compose_overlays(
        photo,
        template=template,
        items=items or _items(),
        style=fixtures.style(),
        zone={"top": 200, "bottom": 250, "left": 54, "right": 54},
        legal_min=20,
        headline_min=44,
        text_max_area_pct=40,
        cfg=CFG,
        halal_mark=kw.pop("halal_mark", None),
        product_box=product_box,
        **kw,
    )


def test_product_clear_of_every_slot_keeps_the_template():
    base = _overlays(None)
    far = _overlays((0.4, 0.5, 0.05, 0.02))
    assert far.boxes == base.boxes
    assert far.skipped == base.skipped == []


def test_no_room_skips_optional_and_flags_the_headline():
    out = _overlays((0.0, 0.08, 1.0, 0.78))
    assert {"element": "cta", "reason": "product_clearance"} in out.skipped
    assert any(f["ruleId"] == "CMP-TXT-01" for f in out.findings)
    assert any(b["role"] == "headline" for b in out.boxes)


def test_logo_moves_to_the_mirrored_corner():
    product = (0.0, 0.08, 0.5, 0.3)
    out = _overlays(product)
    assert out.logo is not None
    assert not _overlap(out.logo["box"], product)
    assert out.logo["box"][0] > 0.5


def test_halal_mark_never_covers_the_product():
    product = (0.55, 0.08, 0.45, 0.25)
    out = _overlays(product, halal_mark=fixtures.halal(), draw_logo=False)
    halal = [m for m in out.marks if m["type"] == "halal_mark"]
    assert halal and not _overlap(halal[0]["box"], product)
    assert halal[0]["box"][0] < 0.5
    crowded = _overlays(product, halal_mark=fixtures.halal())
    assert {"element": "halal_mark", "reason": "product_clearance"} in crowded.skipped
    assert not any(m["type"] == "halal_mark" for m in crowded.marks)


AI = {"ruleId": "AI-01", "text": "Dibuat dengan AI", "placement": "label"}


def _doc(channel: str, generated: bool) -> dict:
    return {
        "id": "ca-01TESTASSET00000000",
        "channelId": channel,
        "layout": [{"role": "product", "box": [0.2, 0.1, 0.6, 0.8]}],
        "lineage": {"rawGenerationIds": ["g-01TESTGEN0000000"] if generated else []},
        "metadata": {"digitalSourceType": "compositeSynthetic" if generated else "none"},
        "file": {"width": 1080, "height": 1080, "ref": "runs/r/composed/x.jpg"},
    }


def _required(doc: dict, disclaimers: list[dict]) -> list[dict]:
    record = handoff.composed_asset_input(
        doc, disclaimers=disclaimers, sku_cluster_id=None, grade_recipe=None
    )
    return record["requiredDisclaimers"]


def test_packshot_without_generated_pixels_needs_no_ai_label():
    assert _required(_doc("shopee_main", generated=False), [AI]) == []
    scoped = {**AI, "channels": ["wa_status_9x16"]}
    assert _required(_doc("shopee_main", generated=False), [scoped]) == []


def test_ai_label_required_on_generated_files_in_scope_only():
    scoped = {**AI, "channels": ["wa_status_9x16"]}
    wanted = [{"ruleId": "AI-01", "text": "Dibuat dengan AI"}]
    assert _required(_doc("wa_status_9x16", generated=True), [scoped]) == wanted
    assert _required(_doc("ig_feed_4x5", generated=True), [scoped]) == []
    other = {"ruleId": "REG-DISC-01", "text": "Harga sudah termasuk PPN", "channels": ["x"]}
    assert _required(_doc("wa_status_9x16", generated=True), [other]) == []


def _headline(photo) -> dict:
    box = (0.3, 0.45, 0.4, 0.3)
    src = fixtures.sources(master=photo, product_box=box, items=_items(), halal_mark=None)
    out = compose_channel(CAT.get("wa_status_9x16"), src, catalog=CAT, cfg=CFG, layouts=LAYOUTS)
    return next(b for b in out.layout if b["role"] == "headline")


def test_headline_on_a_busy_background_gets_a_plate_and_grain_alone_does_not():
    """r-01M42VJMCV7Z7JP5X7EB45ZQKH (ig_feed_4x5): a red headline over chillies, rice and a plate
    passed the luminance ratio (3.17 against 3.0) but was unreadable, and OCR turned it into stray
    words (SLP-C07). Busy detail now forces a plate; preset grain on a plain wall does not."""
    import numpy as np
    from PIL import Image

    rng = np.random.default_rng(3)
    plain = np.full((1920, 1080, 3), (186, 176, 160), np.float64)
    plain += rng.normal(0, 4, (1920, 1080, 1))
    assert "plateColor" not in _headline(Image.fromarray(plain.clip(0, 255).astype(np.uint8)))
    # Dark, detailed cells: light text clears the luminance ratio, the texture still breaks it.
    cells = rng.integers(0, 90, (160, 90, 3)).astype(np.uint8)
    busy = _headline(Image.fromarray(np.kron(cells, np.ones((12, 12, 1), np.uint8))))
    assert "plateColor" in busy, busy
