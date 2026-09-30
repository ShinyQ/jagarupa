"""Channel pack provider (T047, FR-042, research R15).

Installed in the `app.campaign.hooks.channel_provider` slot at startup; the 006 default rules hook
and the 008 rules hook delegate `channel_checks` and `resolve_group` to it. `channel_checks` reads
the composed file through the tenant's composer storage, builds a `CheckSubject` from the
`composed_asset` document (or the 007 `composed-asset-input` projection) and returns
`channel-check.v1` results; `to_rule_result` and `to_finding` map them to the 008 `ruleResult`
and the 006/007 `Finding` shapes.
"""

from __future__ import annotations

import io
import logging
from typing import TYPE_CHECKING, Any

from PIL import Image

from app.campaign.models import Finding
from app.channels.checks import CheckSubject, OcrLine, evaluate
from app.channels.checks._base import clamp_box
from app.channels.checks.geometry import normalize_ext
from app.channels.models import CheckResult
from app.core.errors import JrError

if TYPE_CHECKING:
    from collections.abc import Iterable

    from app.channels.catalog import Catalog
    from app.channels.models import ChannelPack
    from app.composer.storage import ComposerStorage
    from app.library.ports import LibraryBlobStore, LibraryRepository
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

MARK_ROLES = {
    "ai_label": "ai_label",
    "halal_mark": "halal_mark",
    "registration_text": "registration",
}
FIX_MAP = {"post": "post", "regenerate": "regenerate", "input": "none", "none": "none"}
TARGET_MAP = {
    "composer": "composer",
    "art_director": "art_director",
    "user": "none",
    "none": "none",
}
RULE_REASON = {
    "ocr_unavailable": "missing_input",
    "lineage_unavailable": "missing_input",
    "input_missing": "missing_input",
}


def decode(data: bytes) -> Image.Image:
    """RGB pixels of an encoded file; raises `IMAGE_UNREADABLE`."""
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.load()
            return img.convert("RGB")
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise JrError("IMAGE_UNREADABLE") from exc


def ocr_lines(raw: Iterable[Any] | None, width: int, height: int) -> list[OcrLine] | None:
    """OCR lines as `OcrLine`: accepts `OcrLine`, `{text, box}` (normalized x, y, w, h) or
    `{text, polygon|boundingPolygon}` (pixel points, Azure AI Vision Read)."""
    if raw is None:
        return None
    lines = []
    for item in raw:
        if isinstance(item, OcrLine):
            lines.append(item)
            continue
        text = str(item.get("text") or item.get("content") or "")
        box = item.get("box")
        if box is None:
            points = item.get("polygon") or item.get("boundingPolygon") or []
            box = _points_box(points, width, height)
        if text.strip() and box:
            lines.append(OcrLine(text=text, box=clamp_box(list(box))))
    return lines


def _points_box(points: list[Any], width: int, height: int) -> list[float] | None:
    xs, ys = [], []
    for p in points:
        if isinstance(p, dict):
            xs.append(float(p["x"]))
            ys.append(float(p["y"]))
    if not xs or not width or not height:
        return None
    return [
        min(xs) / width,
        min(ys) / height,
        (max(xs) - min(xs)) / width,
        (max(ys) - min(ys)) / height,
    ]


def layout_of(doc: dict[str, Any]) -> list[dict[str, Any]] | None:
    """Layout boxes of the document plus marks and the logo when not already listed."""
    layout = doc.get("layout")
    if layout is None:
        return None
    items = [dict(i) for i in layout if isinstance(i, dict)]
    seen = {(i.get("role"), tuple(i.get("box") or ())) for i in items}
    extra = [
        {"role": MARK_ROLES[m["type"]], "box": m["box"]}
        for m in doc.get("marks") or []
        if m.get("type") in MARK_ROLES and m.get("box")
    ]
    logo_box = (doc.get("logo") or {}).get("box") or doc.get("logoBox")
    if logo_box:
        extra.append({"role": "logo", "box": logo_box})
    for item in extra:
        key = (item["role"], tuple(item["box"]))
        if key not in seen:
            seen.add(key)
            items.append(item)
    return items


def product_box_of(doc: dict[str, Any], layout: list[dict[str, Any]] | None) -> list[float] | None:
    for item in layout or []:
        if item.get("role") == "product" and item.get("box"):
            return list(item["box"])
    for placement in doc.get("productPlacements") or []:
        if placement.get("box"):
            return list(placement["box"])
    return None


def ai_label_of(doc: dict[str, Any], layout: list[dict[str, Any]] | None) -> bool | None:
    if layout is None and doc.get("marks") is None:
        return None
    return any(
        i.get("role") == "ai_label" or i.get("ruleId") == "AI-01" for i in layout or []
    ) or any(m.get("type") == "ai_label" for m in doc.get("marks") or [])


class ChannelPackProviderImpl:
    def __init__(
        self,
        catalog: Catalog,
        *,
        storage: ComposerStorage | None = None,
        library_repo: LibraryRepository | None = None,
        library_blobs: LibraryBlobStore | None = None,
    ) -> None:
        self.catalog = catalog
        self.storage = storage
        self.library_repo = library_repo
        self.library_blobs = library_blobs

    def resolve_group(self, ref: str) -> dict[str, Any]:
        return self.catalog.resolve_group(ref)

    async def channel_checks(
        self,
        ctx: TenantContext,
        composed: dict[str, Any],
        brand: Any = None,
        ocr: list[Any] | None = None,
        *,
        rule_ids: Iterable[str] | None = None,
    ) -> list[dict[str, Any]]:
        del brand  # channel checks depend on the pack and the file, not on the brand
        channel_id = str(composed.get("channelId") or "")
        if not self.catalog.has(channel_id):
            logger.warning("channel checks skipped: unknown channel")
            return []
        pack = self.catalog.get(channel_id)
        subject = await self.subject_for(ctx, pack, composed, ocr=ocr)
        return [r.dump() for r in evaluate(self.catalog, pack, subject, rule_ids=rule_ids)]

    async def subject_for(
        self,
        ctx: TenantContext,
        pack: ChannelPack,
        doc: dict[str, Any],
        *,
        ocr: list[Any] | None = None,
        data: bytes | None = None,
    ) -> CheckSubject:
        """`CheckSubject` from a composed asset document; `data` overrides the stored file."""
        file = doc.get("file") or {}
        ref = file.get("ref") or doc.get("assetRef")
        if data is None and ref and self.storage is not None:
            try:
                data = await self.storage.read(ctx, ref)
            except JrError:
                logger.warning("channel checks: composed file not readable")
                data = None
        image = None
        if data is not None:
            try:
                image = decode(data)
            except JrError:
                image = None
        width = image.width if image else int(file.get("width") or doc.get("width") or 0)
        height = image.height if image else int(file.get("height") or doc.get("height") or 0)
        declared = file.get("format") or (ref.rsplit(".", 1)[-1] if ref and "." in ref else "")
        layout = layout_of(doc)
        mode = doc.get("generationMode") or pack.generationMode
        subject = CheckSubject(
            width=width,
            height=height,
            bytes=len(data) if data is not None else int(file.get("bytes") or 0),
            format=normalize_ext(str(declared)),
            data=data,
            image=image,
            layout=layout,
            ocr=ocr_lines(ocr, width, height),
            product_box=product_box_of(doc, layout),
            lineage=doc.get("lineage"),
            generation_mode=mode,
            metadata=doc.get("metadata"),
            quality_used=file.get("qualityUsed"),
            ai_label_present=ai_label_of(doc, layout),
        )
        if mode == "cutout_on_white" and subject.product_box and image is not None:
            await self._attach_cutout(ctx, doc, subject)
        return subject

    async def _attach_cutout(
        self, ctx: TenantContext, doc: dict[str, Any], subject: CheckSubject
    ) -> None:
        """Mode A: the real cutout (CH-020 reference) and its alpha placed at the product box
        (product mask for CH-005 and CH-026)."""
        if self.library_repo is None or self.library_blobs is None:
            return
        ids = list((doc.get("lineage") or {}).get("libraryAssetIds") or [])
        if not ids:
            return
        try:
            found = await self.library_repo.get_asset(ctx, ids[0])
            cutout = found[0].cutout if found else None
            if cutout is None or cutout.file is None or cutout.status != "ready":
                return
            rgba = Image.open(io.BytesIO(await self.library_blobs.get(ctx, cutout.file)))
            rgba = rgba.convert("RGBA")
        except (JrError, OSError, ValueError) as exc:
            logger.warning("channel checks: cutout not readable: %s", type(exc).__name__)
            return
        bbox = rgba.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
        if bbox:
            rgba = rgba.crop(bbox)
        x, y, w, h = clamp_box(subject.product_box or [0, 0, 1, 1])
        x0, y0 = round(x * subject.width), round(y * subject.height)
        bw = max(1, round((x + w) * subject.width) - x0)
        bh = max(1, round((y + h) * subject.height) - y0)
        placed = rgba.resize((bw, bh), Image.Resampling.LANCZOS)
        mask = Image.new("L", (subject.width, subject.height), 0)
        mask.paste(placed.getchannel("A"), (x0, y0))
        subject.cutout_reference = placed
        subject.product_mask = mask


def to_rule_result(result: CheckResult | dict[str, Any]) -> dict[str, Any]:
    """008 `ruleResult` (copy-rules.v1): `{ruleId, status, owner: "009", reason?}`."""
    data = result.dump() if isinstance(result, CheckResult) else dict(result)
    out: dict[str, Any] = {"ruleId": data["ruleId"], "status": data["status"], "owner": "009"}
    reason = RULE_REASON.get(str(data.get("reason")))
    if reason and data["status"] == "not_evaluated":
        out["reason"] = reason
    return out


def to_finding(result: CheckResult | dict[str, Any]) -> dict[str, Any] | None:
    """006/007 `Finding` for a failed result; None for any other status."""
    data = result.dump() if isinstance(result, CheckResult) else dict(result)
    if data.get("status") != "fail":
        return None
    evidence = ", ".join(f"{k} {data[k]}" for k in ("expected", "actual") if data.get(k))
    finding = Finding(
        ruleId=data["ruleId"],
        severity=data["severity"],
        fix=FIX_MAP.get(str(data.get("fix")), "none"),
        targetAgent=TARGET_MAP.get(str(data.get("targetAgent")), "none"),
        messageKey=data["messageKey"],
        params=data.get("params"),
        region=data.get("region"),
        verified=bool(data.get("verified")),
        evidence=evidence[:300] or None,
    )
    return finding.model_dump(exclude_none=True)
