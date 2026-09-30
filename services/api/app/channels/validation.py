"""`validate_channel_spec` service (T049, FR-045, FR-046, research R16).

Checks one image against one channel pack and returns `validate-channel-spec.response.v1`. The
image is a tenant-relative blob ref (composed files and library copies, resolved only under the
caller's tenant), base64 bytes (JPEG or PNG, at most 8 MB) or a stored composed asset
(`composedAssetId`, which also brings layout and lineage). Bytes are never stored. No model call:
vision parts come back `delegated` and count as not evaluated; OCR runs through Azure AI Vision
Read when configured, otherwise OCR-dependent checks are `not_evaluated` (`ocr_unavailable`).
"""

from __future__ import annotations

import base64
import binascii
import logging
import re
from typing import TYPE_CHECKING, Any

from app.channels.checks import CheckSubject, evaluate
from app.channels.checks.geometry import normalize_ext, sniffed_format
from app.channels.provider import decode
from app.composer import storage as composer_storage
from app.core.errors import JrError
from app.tenancy.blob_paths import resolve

if TYPE_CHECKING:
    from app.channels.catalog import Catalog
    from app.channels.checks.subject import OcrLine
    from app.channels.models import CheckResult
    from app.channels.ocr import VisionReadClient
    from app.channels.provider import ChannelPackProviderImpl
    from app.composer.repository import ComposerRepository
    from app.composer.storage import ComposerStorage
    from app.library.ports import LibraryBlobStore
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

MAX_BYTES = 8 * 1024 * 1024
ADVICE_LABEL_KEY = "channels.advice.label"
ACCEPTED_FORMATS = frozenset({"jpg", "png"})
_LIBRARY_REF = re.compile(
    r"^library/la-[0-9A-Za-z]{10,40}/(?P<name>working|original|cutout)\.(?P<ext>jpg|jpeg|png)$"
)
_LIBRARY_CONTAINER = {"working": "library", "original": "originals", "cutout": "cutouts"}
_MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png"}


class ChannelValidationService:
    def __init__(
        self,
        catalog: Catalog,
        provider: ChannelPackProviderImpl,
        *,
        repository: ComposerRepository | None = None,
        storage: ComposerStorage | None = None,
        library_blobs: LibraryBlobStore | None = None,
        ocr: VisionReadClient | None = None,
    ) -> None:
        self.catalog = catalog
        self.provider = provider
        self.repository = repository
        self.storage = storage
        self.library_blobs = library_blobs
        self.ocr = ocr

    async def validate(self, ctx: TenantContext, request: dict[str, Any]) -> dict[str, Any]:
        pack = self.catalog.get(str(request.get("channelId") or ""))
        ref, b64 = request.get("imageRef"), request.get("imageBase64")
        asset_id = request.get("composedAssetId")
        if ref and b64:
            raise JrError(
                "VALIDATION_ERROR", details={"fields": {"imageRef": "use imageRef or imageBase64"}}
            )
        if not (ref or b64 or asset_id):
            raise JrError(
                "VALIDATION_ERROR", details={"fields": {"imageRef": "an image is required"}}
            )
        doc = await self._composed(ctx, asset_id) if asset_id else None
        if b64:
            data, declared = decode_base64(str(b64)), None
        else:
            path = str(ref or ((doc or {}).get("file") or {}).get("ref") or "")
            data = await self._read_ref(ctx, path)
            declared = path.rsplit(".", 1)[-1] if "." in path else None
        content = sniffed_format(data, "")
        if content not in ACCEPTED_FORMATS:
            raise JrError("IMAGE_UNREADABLE")
        image = decode(data)
        ocr = await self._ocr(data, image.width, image.height)
        if doc is not None:
            subject = await self.provider.subject_for(ctx, pack, doc, ocr=ocr, data=data)
            if declared:
                subject.format = normalize_ext(declared)
        else:
            subject = CheckSubject(
                width=image.width,
                height=image.height,
                bytes=len(data),
                format=normalize_ext(declared or content),
                data=data,
                image=image,
                ocr=ocr,
            )
        results = evaluate(self.catalog, pack, subject, rule_ids=request.get("checks") or None)
        return self.response(pack, subject, results)

    def response(self, pack: Any, subject: CheckSubject, results: list[CheckResult]) -> dict:
        failed = [r for r in results if r.status == "fail"]
        counts = {
            "blocker": sum(r.severity == "BLOCKER" for r in failed),
            "major": sum(r.severity == "MAJOR" for r in failed),
            "minor": sum(r.severity in ("MINOR", "INFO") for r in failed),
            "notEvaluated": sum(r.status in ("not_evaluated", "delegated") for r in results),
        }
        body: dict[str, Any] = {
            "schemaVersion": 1,
            "channelId": pack.channelId,
            "catalogVersion": self.catalog.version,
            "packVerified": bool(pack.verified),
            "summary": summary(counts),
            "counts": counts,
            "image": {
                "width": subject.width,
                "height": subject.height,
                "bytes": subject.bytes,
                "format": subject.format[:10],
            },
            "results": [r.dump() for r in results[:40]],
        }
        if not pack.verified:
            body["adviceLabelKey"] = ADVICE_LABEL_KEY
        return body

    async def _composed(self, ctx: TenantContext, asset_id: str) -> dict[str, Any]:
        doc = await self.repository.get_asset(ctx, asset_id) if self.repository else None
        if doc is None:
            raise JrError("NOT_FOUND")
        return doc

    async def _read_ref(self, ctx: TenantContext, ref: str) -> bytes:
        """Tenant-relative ref to bytes; anything outside the caller's tenant is not found."""
        if self.storage is not None and composer_storage.run_of(ref):
            data = await self.storage.read(ctx, ref)
        elif self.library_blobs is not None and (match := _LIBRARY_REF.match(ref)):
            from app.library.models import FileRef

            loc = resolve(ctx, _LIBRARY_CONTAINER[match["name"]], ref)
            mime = _MIME[match["ext"]]
            data = await self.library_blobs.get(
                ctx, FileRef(container=loc.container, blob=loc.blob_name, mime=mime)
            )
        else:
            raise JrError("NOT_FOUND")
        if len(data) > MAX_BYTES:
            raise JrError("IMAGE_TOO_LARGE", details={"maxBytes": MAX_BYTES})
        return data

    async def _ocr(self, data: bytes, width: int, height: int) -> list[OcrLine] | None:
        if self.ocr is None:
            return None
        try:
            return await self.ocr.read(data, width, height)
        except Exception as exc:  # noqa: BLE001 - OCR outage turns text checks into not_evaluated
            logger.warning("validate_channel_spec OCR unavailable: %s", type(exc).__name__)
            return None


def decode_base64(value: str) -> bytes:
    if len(value) > (MAX_BYTES * 4) // 3 + 8:
        raise JrError("IMAGE_TOO_LARGE", details={"maxBytes": MAX_BYTES})
    try:
        data = base64.b64decode(value.strip(), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise JrError("IMAGE_UNREADABLE") from exc
    if len(data) > MAX_BYTES:
        raise JrError("IMAGE_TOO_LARGE", details={"maxBytes": MAX_BYTES})
    if not data:
        raise JrError("IMAGE_UNREADABLE")
    return data


def summary(counts: dict[str, int]) -> str:
    if counts["blocker"]:
        return "fail_blocker"
    if counts["major"]:
        return "fail_major"
    if counts["minor"] or counts["notEvaluated"]:
        return "warnings"
    return "pass"
