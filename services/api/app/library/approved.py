"""Approved campaign assets into the library (T025, FR-031, research R15).

`add_approved(ctx, composed_asset_id, candidate_id)` creates two 003 `library_asset` records of
kind `approved_campaign` (roles `composed` and `base`) with the 011 campaign fields from
`CampaignLibraryService.campaign_fields`, and pushes both to `assets-idx` with the image vector
from the 003 embedder when available (0 credits). Ids derive from the composed asset and role, so
a retry rewrites the same records. Only the 010 decision service calls this; 003 write models
carry no approved field (unknown fields are ignored on read and never written).
"""

from __future__ import annotations

import hashlib
import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from app.core.errors import JrError
from app.core.ids import iso
from app.library.models import LibraryAsset
from app.library.search.documents import build_document

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)


def _stable(prefix: str, *parts: str) -> str:
    return prefix + hashlib.sha256("|".join(parts).encode()).hexdigest()[:26]


@dataclass
class ApprovedLibraryDeps:
    campaign_library: Any  # 011 CampaignLibraryService
    composer_repo: Any  # 009 ComposerRepository
    campaign_repo: Any  # 006 CampaignRepository
    composer_storage: Any = None
    candidate_storage: Any = None
    image_embedder: Any = None


def _file_ref(container: str, blob: str, mime: str, file: dict[str, Any]) -> dict[str, Any]:
    ref: dict[str, Any] = {"container": container, "blob": blob, "mime": mime}
    for key in ("bytes", "width", "height"):
        if isinstance(file.get(key), int) and file[key] >= 0:
            ref[key] = file[key]
    return ref


class ApprovedLibrary:
    def __init__(self, deps: ApprovedLibraryDeps) -> None:
        self.deps = deps

    async def _vector(self, data: bytes | None) -> list[float] | None:
        if not data or self.deps.image_embedder is None:
            return None
        try:
            return await self.deps.image_embedder.embed_image(data)
        except Exception:  # noqa: BLE001 - the 011 reconciler repairs the index entry
            logger.warning("approved asset image vector unavailable")
            return None

    def _asset(
        self,
        ctx: TenantContext,
        asset_id: str,
        run_id: str,
        sha256: str,
        working: dict[str, Any] | None,
        width: int | None,
        height: int | None,
        file_name: str,
    ) -> LibraryAsset:
        now = iso()
        return LibraryAsset.model_validate(
            {
                "id": asset_id,
                "tenantId": ctx.tenant_id,
                "status": "ready",
                "category": "other",
                "fingerprint": {"sha256": sha256, "width": width, "height": height},
                "safety": {"status": "pass"},
                "files": {"working": working} if working else {},
                "lineage": {
                    "batchId": _stable("lb-", asset_id),
                    "runIds": [run_id],
                    "uploadedBy": ctx.user_id[:80],
                    "fileName": file_name,
                    "uploadedAt": now,
                },
                "createdAt": now,
                "updatedAt": now,
            }
        )

    async def _write(
        self,
        ctx: TenantContext,
        asset: LibraryAsset,
        fields: dict[str, Any],
        data: bytes | None,
    ) -> dict[str, Any]:
        from app.campaign_library.service import approved_index_document

        cl = self.deps.campaign_library
        vector = await self._vector(data)
        if vector is not None:
            asset.embeddings.image = "ok"
        record = {
            **asset.to_doc(),
            **fields,
            "indexState": "current" if cl.search is not None else "none",
        }
        await cl.repo.put_approved(ctx, record)
        if cl.search is not None:
            doc = {
                **build_document(asset, image_vector=vector),
                **approved_index_document({**record, "tenantId": ctx.tenant_id}),
            }
            await cl.search.upsert(ctx, [doc])
        return record

    async def add_approved(
        self, ctx: TenantContext, composed_asset_id: str, candidate_id: str | None
    ) -> list[str]:
        cl = self.deps.campaign_library
        if cl is None:
            raise JrError("NOT_FOUND")
        composed = await self.deps.composer_repo.get_asset(ctx, composed_asset_id)
        if composed is None or not composed.get("file"):
            raise JrError("NOT_FOUND")
        run_id = str(composed.get("runId"))
        approved_at = str(composed.get("approvedAt") or iso())
        file = composed["file"]
        written: list[str] = []

        from app.composer import storage as composer_paths

        loc = composer_paths.location(ctx, file["ref"])
        mime = "image/png" if file.get("format") == "png" else "image/jpeg"
        data = None
        if self.deps.composer_storage is not None:
            try:
                data = await self.deps.composer_storage.read(ctx, file["ref"])
            except Exception:  # noqa: BLE001 - index without a vector
                data = None
        asset = self._asset(
            ctx,
            _stable("la-", composed_asset_id, "composed"),
            run_id,
            file["contentHash"],
            _file_ref(loc.container, loc.blob_name, mime, file),
            file.get("width"),
            file.get("height"),
            f"{composed.get('channelId') or 'composed'}.{file.get('format') or 'jpg'}",
        )
        fields = await cl.campaign_fields(ctx, composed_asset_id, "composed", approved_at)
        await self._write(ctx, asset, fields, data)
        written.append(asset.id)

        cand_id = candidate_id or composed.get("candidateId")
        candidate = (
            await self.deps.campaign_repo.get_doc(ctx, cand_id, "campaign_candidate")
            if cand_id
            else None
        )
        if candidate is not None and candidate.get("workingRef"):
            from app.campaign import storage as candidate_paths

            ref = candidate["workingRef"]
            cand_loc = candidate_paths.location(ctx, ref)
            cand_data = None
            if self.deps.candidate_storage is not None:
                try:
                    cand_data = await self.deps.candidate_storage.read(ctx, ref)
                except Exception:  # noqa: BLE001 - index without a vector
                    cand_data = None
            ext = ref.rsplit(".", 1)[-1]
            cand_mime = {"png": "image/png", "webp": "image/webp"}.get(ext, "image/jpeg")
            sha = hashlib.sha256(cand_data or ref.encode()).hexdigest()
            base = self._asset(
                ctx,
                _stable("la-", composed_asset_id, "base"),
                run_id,
                sha,
                _file_ref(cand_loc.container, cand_loc.blob_name, cand_mime, {}),
                None,
                None,
                f"{cand_id}.{ext}",
            )
            base_fields = await cl.campaign_fields(ctx, composed_asset_id, "base", approved_at)
            base_fields["candidateId"] = cand_id
            await self._write(ctx, base, base_fields, cand_data)
            written.append(base.id)
        return written
