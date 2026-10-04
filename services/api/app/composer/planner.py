"""Per-channel composition plan and render (T029, T035, T054, FR-009 to FR-015, FR-025).

Pure and deterministic for the same inputs (FR-063): `compose_channel` takes the pack and the
prepared sources and returns pixels, the encoded file and the layout record. The async hook
(`hook_impl`) loads sources, stores files and documents, and emits events.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from PIL import Image

from app.channels.catalog import Catalog
from app.channels.models import ChannelPack
from app.composer import crop, encode, grade, packshot, real_photo
from app.composer.config import Layouts
from app.composer.layout import LEGAL_ROLES, BrandStyle, TextItem, compose_overlays

OVERLAY_ELEMENTS = {
    "headline": "headline",
    "subhead": "subhead",
    "price": "price",
    "cta": "cta",
    "badge": "badge",
    "disclaimer": "disclaimer",
    "registration": "registration_text",
    "ai_label": "ai_label",
}


@dataclass
class Sources:
    run_id: str
    candidate_id: str | None
    style: BrandStyle
    master: Image.Image | None = None
    master_id: str | None = None
    product_box: tuple[float, float, float, float] | None = None  # normalized on the master
    raw_generation_ids: list[str] = field(default_factory=list)
    c2pa_present: bool = False
    composited: bool = True
    cutout: Image.Image | None = None
    cutout_id: str | None = None
    library_asset_ids: list[str] = field(default_factory=list)
    real_photo: bytes | None = None
    real_photo_asset_id: str | None = None
    subject_box: tuple[float, float, float, float] | None = None
    negative_zone: str | None = None
    items: list[TextItem] = field(default_factory=list)
    halal_mark: Image.Image | None = None
    halal_skip_reason: str | None = None
    recipe: dict[str, Any] | None = None
    preset_id: str | None = None
    shared_zones: dict[str, list[dict[str, int]]] = field(default_factory=dict)
    master_ops: list[str] = field(default_factory=list)


@dataclass
class Fixes:
    """Channel-stage post-fix switches (post_fix_ops.yaml)."""

    sharpen_factor: float = 1.0
    grain_factor: float = 1.0
    force_footer: bool = False
    fill_override: float | None = None
    applied: set[str] = field(default_factory=set)


@dataclass
class ChannelOutput:
    channel_id: str
    mode: str
    status: str
    missing_reason: str | None = None
    retake_tip: str | None = None
    image: Image.Image | None = None
    encoded: encode.Encoded | None = None
    layout: list[dict[str, Any]] = field(default_factory=list)
    logo: dict[str, Any] | None = None
    marks: list[dict[str, Any]] = field(default_factory=list)
    skipped: list[dict[str, str]] = field(default_factory=list)
    findings: list[dict[str, Any]] = field(default_factory=list)
    overlay_log: list[str] = field(default_factory=list)
    operations: list[str] = field(default_factory=list)
    product_box: list[float] | None = None
    mask: Image.Image | None = None
    cutout_reference: Image.Image | None = None
    source_upscale: float | None = None
    source_type: str | None = None
    text_area_pct: float = 0.0
    zone: dict[str, int] | None = None
    fixes_applied: list[str] = field(default_factory=list)


def _skip_all(items: list[TextItem], sources: Sources, reason: str) -> list[dict[str, str]]:
    out = [{"element": OVERLAY_ELEMENTS[i.role], "reason": reason} for i in items]
    if sources.style.logos:
        out.append({"element": "logo", "reason": reason})
    if sources.halal_mark is not None:
        out.append({"element": "halal_mark", "reason": reason})
    unique = {(s["element"], s["reason"]): s for s in out}
    return list(unique.values())


def _zones(pack: ChannelPack, sources: Sources) -> list[dict[str, int]]:
    zones = [pack.safeZone.as_dict()]
    if pack.layoutClass == "story":
        zones.extend(sources.shared_zones.get("story", []))
    return zones


def compose_channel(
    pack: ChannelPack,
    sources: Sources,
    *,
    catalog: Catalog,
    cfg: dict[str, Any],
    layouts: Layouts,
    fixes: Fixes | None = None,
    lang: str = "id",
) -> ChannelOutput:
    fixes = fixes or Fixes()
    size = pack.size
    max_up = float(catalog.defaults["maxUpscale"])
    out = ChannelOutput(pack.channelId, pack.generationMode, "composed")
    items = list(sources.items)
    lineage_ref = f"{sources.run_id}:{pack.channelId}"

    if pack.generationMode == "cutout_on_white":
        if sources.cutout is None:
            return _missing(out, "cutout_missing", "channels.retake.cutout_missing")
        bg = cfg["modeA"]["background"].get(pack.backgroundRule, "#FFFFFF")
        shot = packshot.compose(
            sources.cutout,
            size,
            fill_range=pack.productFillPct,
            background=bg,
            cfg=cfg["modeA"],
            max_upscale=max_up,
            fill_override=fixes.fill_override,
        )
        out.image, out.product_box, out.mask = shot.image, shot.product_box, shot.mask
        out.cutout_reference = shot.product
        out.source_upscale = shot.scale
        out.operations = ["packshot", "resize"]
        out.skipped = _skip_all(items, sources, "overlays_not_allowed")
        out.source_type = None
    elif pack.generationMode == "real_photo_only":
        if sources.real_photo is None:
            return _missing(out, "source_asset_deleted", "channels.retake.source_asset_deleted")
        photo = real_photo.process(
            sources.real_photo,
            size,
            subject_box=sources.subject_box,
            cfg=cfg["realPhoto"],
            max_upscale=max_up,
        )
        if photo.image is None:
            return _missing(out, photo.missing_reason or "compose_failed", photo.retake_tip)
        out.image, out.product_box = photo.image, photo.product_box
        out.operations = photo.operations
        out.retake_tip = photo.retake_tip
        out.source_type = None
        if pack.overlaysAllowed:
            template = layouts.template(pack.layoutClass, "outlet_card")
            zone = pack.safeZone.as_dict()
            result = compose_overlays(
                out.image,
                template=template,
                items=[],
                style=sources.style,
                zone=zone,
                legal_min=catalog.legal_min_px(pack),
                headline_min=catalog.headline_min_px(pack),
                text_max_area_pct=pack.textMaxAreaPct,
                cfg=cfg,
                halal_mark=None,
                product_box=out.product_box,
            )
            out.image, out.layout, out.logo = result.image, result.boxes, result.logo
            out.overlay_log, out.findings = result.overlay_log, result.findings
            out.zone = zone
            out.skipped = [
                *result.skipped,
                *[
                    s
                    for s in _skip_all(items, sources, "overlays_not_allowed")
                    if s["element"] != "logo"
                ],
            ]
            if result.overlay_log:
                out.operations.append("marks")
        else:
            out.skipped = _skip_all(items, sources, "overlays_not_allowed")
    else:
        if sources.master is None:
            return _missing(out, "no_compatible_master", "channels.retake.no_compatible_master")
        plan = crop.plan(
            sources.master.size,
            size,
            sources.product_box,
            max_upscale=max_up,
            margin_pct=float(cfg["upscale"]["productMarginPct"]),
        )
        if plan is None:
            return _missing(out, "no_compatible_master", "channels.retake.no_compatible_master")
        photo = crop.apply(sources.master, plan, size)
        out.source_upscale = round(plan.scale, 4)
        out.product_box = crop.map_box(sources.product_box, sources.master.size, plan)
        ops = [*sources.master_ops, "crop", "resize"]
        seed = grade.seed_for(sources.run_id, pack.channelId)
        photo, grade_ops = grade.grade(
            photo,
            sources.recipe,
            seed=seed,
            cfg=cfg["grade"],
            sharpen_factor=fixes.sharpen_factor,
            grain_factor=fixes.grain_factor,
        )
        ops.extend(grade_ops)
        if not any(i.role == "ai_label" for i in items):
            label = cfg["aiLabel"]
            items.append(TextItem("ai_label", label.get(lang) or label["id"], label["ruleId"]))
        zone = _effective(pack, sources)
        halal = sources.halal_mark
        result = compose_overlays(
            photo,
            template=layouts.template(pack.layoutClass),
            items=items,
            style=sources.style,
            zone=zone,
            legal_min=catalog.legal_min_px(pack),
            headline_min=catalog.headline_min_px(pack),
            text_max_area_pct=pack.textMaxAreaPct,
            cfg=cfg,
            halal_mark=halal,
            negative_zone=sources.negative_zone,
            force_footer=fixes.force_footer,
            product_box=out.product_box,
        )
        out.image = result.image
        out.layout, out.logo, out.marks = result.boxes, result.logo, result.marks
        out.skipped, out.findings = result.skipped, result.findings
        out.overlay_log, out.text_area_pct = result.overlay_log, result.text_area_pct
        out.zone = zone
        if sources.halal_skip_reason:
            out.skipped.append({"element": "halal_mark", "reason": sources.halal_skip_reason})
        ops.extend(["typeset", "marks"] if result.overlay_log else [])
        out.operations = ops
        out.source_type = "compositeSynthetic" if sources.composited else "trainedAlgorithmicMedia"

    if out.product_box is not None:
        out.layout.append({"role": "product", "box": out.product_box})
    out.encoded = encode.encode(
        out.image,
        formats=pack.formats,
        cap_kb=catalog.cap_kb(pack),
        quality_range=tuple(cfg["quality"]["search"]),
        max_encodes=int(cfg["quality"]["maxEncodes"]),
        progressive_below_kb=int(cfg["quality"]["progressiveBelowKb"]),
        source_type=out.source_type,
        lineage_ref=lineage_ref,
    )
    out.operations.append("encode")
    out.fixes_applied = sorted(fixes.applied)
    meta = out.encoded.metadata
    if out.encoded.over_cap:
        out.findings.append({"ruleId": "CH-003", "severity": "BLOCKER", "fix": "post"})
    if meta["forbiddenFound"] or (out.source_type and not meta["xmpWritten"]):
        out.findings.append({"ruleId": "CMP-META-01", "severity": "BLOCKER", "fix": "post"})
    if any(f["severity"] == "BLOCKER" for f in out.findings):
        out.status = "blocked"
    return out


def _effective(pack: ChannelPack, sources: Sources) -> dict[str, int]:
    from app.composer.layout import effective_zone

    return effective_zone(pack.size, _zones(pack, sources), sources.style.margin_pct)


def _missing(out: ChannelOutput, reason: str, tip: str | None) -> ChannelOutput:
    out.status = "missing"
    out.missing_reason = reason
    out.retake_tip = tip
    return out


def legal_items(items: list[TextItem]) -> list[TextItem]:
    return [i for i in items if i.role in LEGAL_ROLES]
