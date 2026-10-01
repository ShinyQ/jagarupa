"""Guardian evidence files (T019, data-model section 1, research R16).

Crops (OCR regions, the fidelity pair at equal size) and an annotated overview are written under
`assets/<tenantId>/runs/<runId>/guardian/<verdictId>/` through the 001 path helper. Refs handed to
documents and the report are relative to the tenant root and never carry the tenant id or a URL.
Size caps: 200 KB per crop, 400 KB for the overview (JPEG quality steps down until it fits).
The browser reads them only through per-blob 15-minute read links after an ownership check.
"""

from __future__ import annotations

import io
import re
from typing import TYPE_CHECKING, Any, Protocol
from urllib.parse import quote

import numpy as np
from PIL import Image, ImageDraw

from app.campaign.storage import CONTAINER, LINK_MINUTES, link_expiry
from app.core.errors import JrError
from app.tenancy.blob_paths import BlobLocation, resolve

if TYPE_CHECKING:
    from app.core.config import Settings
    from app.guardian.checks.base import Box
    from app.tenancy.context import TenantContext

CROP_MAX_BYTES = 200_000
OVERVIEW_MAX_BYTES = 400_000
_NAME = re.compile(r"^(ocr-[0-9]{1,2}\.jpg|fidelity-orig\.png|fidelity-cand\.png|overview\.jpg)$")
_REF = re.compile(
    r"^runs/(r-[0-9A-Za-z]{10,40})/guardian/(gv-[0-9A-Za-z_-]{10,160})/"
    r"(ocr-[0-9]{1,2}\.jpg|fidelity-orig\.png|fidelity-cand\.png|overview\.jpg)$"
)


_ASSET_REF = re.compile(r"^runs/(r-[0-9A-Za-z]{10,40})/[0-9A-Za-z_./-]{3,400}$")


def asset_run_id(ref: str) -> str | None:
    """Run id of a tenant-relative run asset ref (composed assets from 009)."""
    match = _ASSET_REF.match(ref or "")
    return match.group(1) if match and ".." not in ref else None


def evidence_ref(run_id: str, verdict_id: str, name: str) -> str:
    if not _NAME.match(name):
        raise ValueError(f"unsupported evidence name {name}")
    return f"runs/{run_id}/guardian/{verdict_id}/{name}"


def parse_ref(ref: str) -> tuple[str, str, str] | None:
    """(runId, verdictId, name) of a well-formed evidence ref, else None."""
    match = _REF.match(ref or "")
    return (match.group(1), match.group(2), match.group(3)) if match else None


def location(ctx: TenantContext, ref: str) -> BlobLocation:
    if parse_ref(ref) is None:
        raise JrError("GUARDIAN_EVIDENCE_NOT_FOUND")
    return resolve(ctx, CONTAINER, ref)


def encode_jpeg(image: np.ndarray | Image.Image, max_bytes: int) -> bytes:
    img = image if isinstance(image, Image.Image) else Image.fromarray(image)
    img = img.convert("RGB")
    for quality in (85, 75, 65, 55, 45):
        out = io.BytesIO()
        img.save(out, "JPEG", quality=quality)
        if out.tell() <= max_bytes:
            return out.getvalue()
        if quality == 55 and max(img.size) > 640:
            img.thumbnail((640, 640))
    return out.getvalue()


def encode_png(image: np.ndarray, max_bytes: int = CROP_MAX_BYTES) -> bytes:
    img = Image.fromarray(image).convert("RGB")
    while True:
        out = io.BytesIO()
        img.save(out, "PNG", optimize=True)
        if out.tell() <= max_bytes or max(img.size) <= 96:
            return out.getvalue()
        img = img.resize((max(1, img.width * 3 // 4), max(1, img.height * 3 // 4)))


def crop(image: np.ndarray, box: Box, pad: float = 0.02) -> np.ndarray:
    h, w = image.shape[:2]
    x, y, bw, bh = box
    x0 = max(0, int((x - pad) * w))
    y0 = max(0, int((y - pad) * h))
    x1 = min(w, int((x + bw + pad) * w) + 1)
    y1 = min(h, int((y + bh + pad) * h) + 1)
    if x1 <= x0 or y1 <= y0:
        return image[:1, :1]
    return image[y0:y1, x0:x1]


def overview(image: np.ndarray, regions: list[Box], max_edge: int = 1024) -> bytes:
    """Downscaled image with numbered 2 px outlines (the report draws its own overlay; this file
    is the audit copy)."""
    img = Image.fromarray(image).convert("RGB")
    img.thumbnail((max_edge, max_edge))
    draw = ImageDraw.Draw(img)
    for i, (x, y, bw, bh) in enumerate(regions, start=1):
        box = (x * img.width, y * img.height, (x + bw) * img.width, (y + bh) * img.height)
        draw.rectangle(box, outline=(220, 38, 38), width=2)
        draw.text((box[0] + 3, box[1] + 2), str(i), fill=(220, 38, 38))
    return encode_jpeg(img, OVERVIEW_MAX_BYTES)


class EvidenceStore(Protocol):
    async def put(self, ctx: TenantContext, ref: str, data: bytes, mime: str) -> None: ...

    async def read_link(self, ctx: TenantContext, ref: str) -> tuple[str, str]:
        """(url, expiresAt), 15 minutes, read only, one blob."""

    async def read_asset(self, ctx: TenantContext, ref: str) -> bytes:
        """Bytes of a tenant-relative run asset (`runs/<runId>/...`, container `assets`)."""


class AzureEvidenceStore:
    """Keyless; reuses the 006 candidate storage client and delegation key cache."""

    def __init__(self, settings: Settings, candidates: Any) -> None:
        self._settings = settings
        self._candidates = candidates

    async def put(self, ctx: TenantContext, ref: str, data: bytes, mime: str) -> None:
        from azure.storage.blob import ContentSettings

        loc = location(ctx, ref)
        blob = self._candidates._client().get_blob_client(loc.container, loc.blob_name)
        await blob.upload_blob(
            data,
            overwrite=True,
            content_settings=ContentSettings(content_type=mime),
            metadata={"source": "jagarupa-guardian"},
        )

    async def read_asset(self, ctx: TenantContext, ref: str) -> bytes:
        from azure.core.exceptions import ResourceNotFoundError

        if asset_run_id(ref) is None:
            raise JrError("NOT_FOUND")
        loc = resolve(ctx, CONTAINER, ref)
        blob = self._candidates._client().get_blob_client(loc.container, loc.blob_name)
        try:
            stream = await blob.download_blob()
            return await stream.readall()
        except ResourceNotFoundError as exc:
            raise JrError("NOT_FOUND") from exc

    async def read_link(self, ctx: TenantContext, ref: str) -> tuple[str, str]:
        from app.library.storage import account_name_from, sas_key_provider
        from app.tenancy.blob_paths import issue_read_sas

        loc = location(ctx, ref)
        if self._candidates._keys is None:
            self._candidates._keys = sas_key_provider(self._settings, self._candidates._client())
        sas = await issue_read_sas(
            ctx,
            loc,
            account_name=account_name_from(self._settings),
            key_provider=self._candidates._keys,
            minutes=LINK_MINUTES,
        )
        base = self._settings.azure_storage_blob_endpoint.rstrip("/")
        return f"{base}/{loc.container}/{quote(loc.blob_name)}?{sas}", link_expiry()
