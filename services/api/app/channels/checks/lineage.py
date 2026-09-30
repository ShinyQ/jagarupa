"""CH-019 no generated pixels, CH-020 packshot product pixels equal the real cutout (SSIM inside
the mask; the props and scenery part is delegated to vision) and CH-021 TikTok Shop AI label."""

from __future__ import annotations

import numpy as np

from app.channels.checks._base import (
    Env,
    Outcome,
    clamp_box,
    failed,
    fmt,
    missing,
    not_applicable,
    passed,
    product_box,
    rgb,
)
from app.channels.checks.provenance import generated_pixels


def ch019(env: Env) -> Outcome:
    lineage = env.subject.lineage
    if lineage is None:
        return missing("lineage_unavailable")
    allowed = {str(op) for op in env.params.get("allowedOperations") or []}
    raw = list(lineage.get("rawGenerationIds") or [])
    ops = [str(op) for op in lineage.get("operations") or []]
    extra = sorted(set(ops) - allowed)
    expected = "no generated pixels, operations in allow list"
    if raw:
        return failed(expected, f"{len(raw)} generated source(s)", kind="generated")
    if extra:
        return failed(expected, ", ".join(extra)[:120], kind="operation")
    return passed(expected, ", ".join(ops)[:120] or "no operations")


def ch020(env: Env) -> Outcome:
    s = env.subject
    pixels, box = rgb(s), product_box(s)
    if s.cutout_reference is None or box is None:
        return missing("lineage_unavailable")
    if pixels is None:
        return missing("input_missing")
    min_ssim = float(env.params["minSsim"])
    score = masked_ssim(pixels, box, s.cutout_reference)
    expected = f"SSIM inside mask >= {fmt(min_ssim)}"
    if score is None:
        return missing("input_missing")
    if score < min_ssim:
        return failed(expected, f"SSIM {score:.3f}", clamp_box(box))
    return passed(expected, f"SSIM {score:.3f}")


def masked_ssim(pixels: np.ndarray, box: list[float], cutout) -> float | None:
    """Mean SSIM (Gaussian window, sigma 1.5) of the composed product region vs the real cutout,
    averaged over the cutout alpha > 50%."""
    import cv2
    from PIL import Image

    h, w = pixels.shape[:2]
    x, y, bw, bh = clamp_box(box)
    x0, y0 = round(x * w), round(y * h)
    x1, y1 = round((x + bw) * w), round((y + bh) * h)
    if x1 - x0 < 8 or y1 - y0 < 8:
        return None
    region = pixels[y0:y1, x0:x1]
    ref = cutout.convert("RGBA")
    if ref.size != (x1 - x0, y1 - y0):
        ref = ref.resize((x1 - x0, y1 - y0), Image.Resampling.LANCZOS)
    ref_arr = np.asarray(ref)
    mask = ref_arr[..., 3] >= 128
    if mask.sum() < 64:
        return None
    # The reference is laid over the composed region so the window never sees the transparent
    # fill of the cutout; only product pixels can differ.
    alpha = ref_arr[..., 3:4].astype(np.float64) / 255.0
    expected = ref_arr[..., :3] * alpha + region.astype(np.float64) * (1 - alpha)
    a = cv2.cvtColor(region, cv2.COLOR_RGB2GRAY).astype(np.float64)
    b = cv2.cvtColor(expected.round().astype(np.uint8), cv2.COLOR_RGB2GRAY).astype(np.float64)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2

    def blur(img: np.ndarray) -> np.ndarray:
        return cv2.GaussianBlur(img, (11, 11), 1.5)

    mu_a, mu_b = blur(a), blur(b)
    var_a = blur(a * a) - mu_a**2
    var_b = blur(b * b) - mu_b**2
    cov = blur(a * b) - mu_a * mu_b
    ssim = ((2 * mu_a * mu_b + c1) * (2 * cov + c2)) / (
        (mu_a**2 + mu_b**2 + c1) * (var_a + var_b + c2)
    )
    return float(ssim[mask].mean())


def ch021(env: Env) -> Outcome:
    s = env.subject
    if generated_pixels(env) is False:
        return not_applicable()
    labelled = s.ai_label_present
    if s.layout is not None:
        labelled = bool(labelled) or any(i.get("role") == "ai_label" for i in s.layout)
    if labelled is None:
        return missing("input_missing")
    if labelled:
        return passed("AI label or listing flag", "present")
    return failed("AI label or listing flag", "missing")


EVALUATORS = {"CH-019": ch019, "CH-020": ch020, "CH-021": ch021}
