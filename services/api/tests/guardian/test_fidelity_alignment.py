"""SLP-C09 against real composites: the Guardian crop, the mask and the 006 composite all use the
same tight product box (cutout trimmed to its alpha bbox), so a product pasted from a cutout with
a transparent border passes and a genuinely recoloured product still fails."""

from __future__ import annotations

import io
from types import SimpleNamespace

import numpy as np
from PIL import Image, ImageDraw

from app.campaign import composite as cp
from app.guardian.checks.base import CheckContext, OcrWord
from app.guardian.checks.code import CODE_CHECKS
from app.guardian.hooks_impl import box_from_composite, mask_from_cutout, trimmed_cutout

FID = {
    "phashMax": 8,
    "ssimMinComposited": 0.9,
    "ssimMinRendered": 0.8,
    "deltaEMax": 4,
    "deltaEMaxFinal": 6,
    "cosineMin": 0.85,
    "labelRatioMin": 0.9,
}
SIZE = (1080, 1350)


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def library_cutout(shift: tuple[int, int, int] = (0, 0, 0)) -> bytes:
    """A 003-style cutout: a textured, labelled jar with rembg alpha (254 inside) on a canvas
    with a wide, uneven transparent border (the layout that broke the comparison)."""
    rng = np.random.default_rng(7)
    w, h = 300, 420
    blocks = rng.integers(40, 220, (14, 10, 3)).astype(np.int16)
    rgb = np.kron(blocks, np.ones((h // 14, w // 10, 1), np.int16))
    rgb[:60] = (200, 30, 40)
    rgb[190:230, 60:240] = (235, 225, 200)
    rgb += rng.integers(-10, 11, size=rgb.shape, dtype=np.int16)
    rgb += np.array(shift, np.int16)
    alpha = Image.new("L", (w, h), 0)
    ImageDraw.Draw(alpha).rounded_rectangle([0, 0, w - 1, h - 1], radius=30, fill=254)
    jar = Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").convert("RGBA")
    jar.putalpha(alpha)
    canvas = Image.new("RGBA", (1024, 1024), (0, 0, 0, 0))
    canvas.paste(jar, (310, 190))
    return _png(canvas)


def scene() -> bytes:
    rng = np.random.default_rng(3)
    base = np.full((SIZE[1], SIZE[0], 3), (40, 150, 70), np.int16)
    base += rng.integers(-8, 9, size=base.shape, dtype=np.int16)
    return _png(Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), "RGB"))


def composite(cutout_raw: bytes, placement: str = "left_third") -> tuple[np.ndarray, list[int]]:
    """What 006 does: trim once at reference load, plan the box, paste."""
    tight, wh = cp.trim_cutout(cutout_raw)
    box = cp.placement_box(SIZE, placement, 0.45, wh)
    out, record = cp.composite_back(scene(), tight, box)
    return np.asarray(Image.open(io.BytesIO(out)).convert("RGB")), record["box"]


def evaluate(image: np.ndarray, record_box: list[int], library_raw: bytes):
    """What the in-loop gate does: library cutout (untrimmed bytes) through `_Inputs.cutout`,
    box from the composite record, mask from the cutout."""
    size = (image.shape[1], image.shape[0])
    candidate = SimpleNamespace(composite=SimpleNamespace(box=record_box))
    box = box_from_composite(candidate, size)  # type: ignore[arg-type]
    cutout = trimmed_cutout(library_raw)
    mask = mask_from_cutout(library_raw, box, size)
    rgba = np.asarray(Image.open(io.BytesIO(cutout)).convert("RGBA"))
    cx = CheckContext(stage="in_loop", image=image, product_box=box, product_mask=mask, cutout=rgba)
    return CODE_CHECKS["SLP-C09"](cx, FID)


def test_composite_from_bordered_cutout_passes_fidelity() -> None:
    raw = library_cutout()
    image, box = composite(raw)
    out = evaluate(image, box, raw)
    assert out.status == "pass", out.metrics
    assert out.metrics["deltaE"] < 1.5 and out.metrics["ssim"] > 0.95


def test_genuinely_recoloured_product_fails_fidelity() -> None:
    raw = library_cutout()
    image, box = composite(library_cutout(shift=(45, -25, -25)))
    out = evaluate(image, box, raw)
    assert out.status == "fail"
    assert out.metrics["deltaE"] > 4


def test_product_cut_by_the_frame_edge_is_compared_on_its_visible_part() -> None:
    """Composite-back may paste over a product the engine drew at the frame edge: the record box
    leaves the frame, the Guardian box is clipped and the cut part is restored from the aspect."""
    raw = library_cutout()
    tight, wh = cp.trim_cutout(raw)
    box = (SIZE[0] - 200, 500, 300, 420)
    out, record = cp.composite_back(scene(), tight, box)
    image = np.asarray(Image.open(io.BytesIO(out)).convert("RGB"))
    result = evaluate(image, record["box"], raw)
    assert result.status == "pass", result.metrics
    assert result.metrics["deltaE"] < 1.5


def _label_outcome(words: list[str], label: str):
    """A pixel-exact composite, with OCR words placed on the product box in the given order."""
    raw = library_cutout()
    image, record_box = composite(raw)
    size = (image.shape[1], image.shape[0])
    box = box_from_composite(SimpleNamespace(composite=SimpleNamespace(box=record_box)), size)  # type: ignore[arg-type]
    x, y, w, h = box
    ocr = [
        OcrWord(text, 0.95, (x + w * 0.1, y + h * (0.1 + 0.1 * i), w * 0.3, h * 0.05))
        for i, text in enumerate(words)
    ]
    cx = CheckContext(
        stage="in_loop",
        image=image,
        product_box=box,
        product_mask=mask_from_cutout(raw, box, size),
        cutout=np.asarray(Image.open(io.BytesIO(trimmed_cutout(raw))).convert("RGBA")),
        ocr=ocr,
        label_text=label,
    )
    return CODE_CHECKS["SLP-C09"](cx, FID)


def test_label_read_in_another_order_with_a_one_digit_token_passes() -> None:
    """Live failure 2026-10-04: OCR dropped the "5" (stray-text minimum length) and read the label
    lines out of order, so a pixel-exact product failed on the label ratio."""
    out = _label_outcome(
        ["Level", "5", "Bu", "Sari", "Keripik", "Pedas"], "Bu Sari; Keripik Pedas; Level 5"
    )
    assert out.status == "pass", (out.metrics, out.evidence)
    assert out.metrics["labelRatio"] == 1.0


def test_a_different_label_still_fails() -> None:
    out = _label_outcome(["Bu", "Sari", "Sambal", "Bawang"], "Bu Sari; Keripik Pedas; Level 5")
    assert out.status == "fail"
    assert out.evidence == "label"


def test_final_stage_reads_grade_saturation_as_a_delta() -> None:
    """Live failure 2026-10-04: the handoff sends `saturation` as a delta (-0.1 for a 0.9
    pullback, per the composed-asset-input contract) and the check used it as the factor, so the
    reference went grey and every graded final asset failed (delta E about 22)."""
    import cv2

    raw = library_cutout()
    image, record_box = composite(raw)
    hsv = cv2.cvtColor(image, cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[..., 1] = np.clip(hsv[..., 1] * 0.9, 0, 255)
    graded = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)
    size = (graded.shape[1], graded.shape[0])
    box = box_from_composite(SimpleNamespace(composite=SimpleNamespace(box=record_box)), size)  # type: ignore[arg-type]
    cx = CheckContext(
        stage="final",
        image=graded,
        product_box=box,
        product_mask=mask_from_cutout(raw, box, size),
        cutout=np.asarray(Image.open(io.BytesIO(trimmed_cutout(raw))).convert("RGBA")),
        composited=True,
        grade_recipe={"saturation": -0.1},
    )
    out = CODE_CHECKS["SLP-C09"](cx, FID)
    assert out.status == "pass", out.metrics
    assert out.metrics["deltaE"] < 2
