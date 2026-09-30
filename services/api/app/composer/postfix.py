"""Post-fix engine (T056, FR-016, FR-039 to FR-041, research R17).

Guardian findings with `fix: post` are mapped by rule id to deterministic Composer operations from
`post_fix_ops.yaml`. Master-stage operations (saturation pull-back, re-paste of the real cutout
with Reinhard colour transfer, feathered edge and contact shadow) run on the master before any
crop; channel-stage operations switch the per-channel render. Unknown ids are reported as INFO
`CMP-FIX-01` and left open. Post fixes never consume a loop and never call an image model.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from app.composer import grade
from app.composer.config import PostFixCatalog
from app.composer.planner import Fixes


@dataclass
class PostFixPlan:
    master_ops: list[dict[str, Any]] = field(default_factory=list)
    channel_ops: list[dict[str, Any]] = field(default_factory=list)
    applied: list[str] = field(default_factory=list)
    not_applied: list[str] = field(default_factory=list)


def plan(findings: list[Any], catalog: PostFixCatalog) -> PostFixPlan:
    out = PostFixPlan()
    seen: set[str] = set()
    for finding in findings:
        rule_id = finding.ruleId if hasattr(finding, "ruleId") else finding.get("ruleId")
        if not rule_id or rule_id in seen:
            continue
        seen.add(rule_id)
        op = catalog.op_for(rule_id)
        if op is None:
            out.not_applied.append(rule_id)
            continue
        entry = {"ruleId": rule_id, **op}
        (out.master_ops if op["stage"] == "master" else out.channel_ops).append(entry)
        out.applied.append(rule_id)
    return out


def _reinhard(src: np.ndarray, ref: np.ndarray, alpha: np.ndarray) -> np.ndarray:
    """Match the mean and std of `src` (product pixels) toward the surrounding `ref` ring,
    limited to a gentle 30% blend so the real product colour stays recognisable."""
    mask = alpha > 0.5
    if mask.sum() < 16 or ref.size == 0:
        return src
    s_mean, s_std = src[mask].mean(axis=0), src[mask].std(axis=0) + 1e-6
    r_mean, r_std = ref.reshape(-1, 3).mean(axis=0), ref.reshape(-1, 3).std(axis=0) + 1e-6
    matched = (src - s_mean) * (r_std / s_std) + r_mean
    return src * 0.7 + matched * 0.3


def repaste_cutout(
    master: Image.Image,
    cutout: Image.Image,
    box: tuple[float, float, float, float],
    feather_px: int,
) -> Image.Image:
    w, h = master.size
    x, y = round(box[0] * w), round(box[1] * h)
    bw, bh = max(1, round(box[2] * w)), max(1, round(box[3] * h))
    rgba = cutout.convert("RGBA")
    bbox = rgba.getchannel("A").getbbox() or (0, 0, *rgba.size)
    product = rgba.crop(bbox).resize((bw, bh), Image.Resampling.LANCZOS)
    alpha = product.getchannel("A")
    if feather_px > 0:
        alpha = alpha.filter(ImageFilter.GaussianBlur(feather_px))
    base = master.convert("RGB").copy()
    ring = np.asarray(
        base.crop((max(0, x - 12), max(0, y - 12), min(w, x + bw + 12), min(h, y + bh + 12))),
        dtype=np.float64,
    )
    src = np.asarray(product.convert("RGB"), dtype=np.float64)
    matched = _reinhard(src, ring, np.asarray(alpha, dtype=np.float64) / 255.0)
    product_rgb = Image.fromarray(matched.clip(0, 255).astype(np.uint8), "RGB")
    shadow = Image.new("L", base.size, 0)
    ImageDraw.Draw(shadow).ellipse(
        (x + bw * 0.1, y + bh - bh * 0.03, x + bw * 0.9, y + bh + bh * 0.05), fill=90
    )
    shadow = shadow.filter(ImageFilter.GaussianBlur(max(2, bh // 40)))
    base = Image.composite(Image.new("RGB", base.size, (0, 0, 0)), base, shadow)
    base.paste(product_rgb, (x, y), alpha)
    return base


def apply_master(
    master: Image.Image,
    ops: list[dict[str, Any]],
    *,
    cutout: Image.Image | None,
    product_box: tuple[float, float, float, float] | None,
) -> tuple[Image.Image, list[str], list[str]]:
    """(master, lineage operations, rule ids not applicable for lack of inputs)."""
    lineage: list[str] = []
    skipped: list[str] = []
    for op in ops:
        params = op.get("params") or {}
        if op["op"] == "saturation_pullback":
            master = grade.saturation_pullback(master, float(params.get("factor", 0.88)))
            lineage.append("saturation_pullback")
        elif op["op"] == "repaste_cutout":
            if cutout is None or product_box is None:
                skipped.append(op["ruleId"])
                continue
            master = repaste_cutout(master, cutout, product_box, int(params.get("featherPx", 1)))
            lineage.append("repaste_cutout")
    return master, list(dict.fromkeys(lineage)), skipped


def channel_fixes(ops: list[dict[str, Any]], *, mode: str, fill_range: Any) -> Fixes:
    """Only operations that change this channel's render (or are already satisfied by the
    mode, for example no overlays on overlay-free packs) count as applied."""
    fixes = Fixes()
    for op in ops:
        params = op.get("params") or {}
        name = op["op"]
        applied = True
        if name == "reduce_sharpen" and mode == "generate":
            fixes.sharpen_factor = float(params.get("factor", 0.5))
        elif name == "add_grain" and mode == "generate":
            fixes.grain_factor = float(params.get("sigmaBoost", 1.5))
        elif name == "relayout_footer" and mode == "generate":
            fixes.force_footer = True
        elif name == "rescale_product" and mode == "cutout_on_white" and fill_range:
            fixes.fill_override = (fill_range[0] + fill_range[1]) / 2
        elif name in ("regrade", "relayout", "replace_logo") and mode == "generate":
            pass  # the render re-applies the brand grade, layout budget and logo rules
        elif name in ("strip_overlays", "rewhiten_background") and mode == "cutout_on_white":
            pass  # Mode A draws no overlays on a pure background by construction
        elif name in ("reencode", "rewrite_metadata"):
            pass  # every render re-encodes and rewrites provenance metadata
        else:
            applied = False
        if applied:
            fixes.applied.add(op["ruleId"])
    return fixes
