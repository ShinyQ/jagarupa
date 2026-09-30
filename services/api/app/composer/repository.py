"""Composer documents (T015, data-model sections 4 and 6).

`composed_asset` (id `ca-<ulid>`) and `listing_pack_export` (id `lpx-<runId>`) live in `jr/runs`
next to the run document (HPK `/tenantId,/id`) through the 006 campaign repository, so every read
is keyed by the context tenant and another tenant's document is simply not found.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from app.core.ids import iso

if TYPE_CHECKING:
    from app.campaign.repository import CampaignRepository
    from app.tenancy.context import TenantContext

ASSET_TYPE = "composed_asset"
EXPORT_TYPE = "listing_pack_export"
RESULT_TYPE = "campaign_result"


def export_id(run_id: str) -> str:
    return f"lpx-{run_id}"


class ComposerRepository:
    def __init__(self, repo: CampaignRepository) -> None:
        self.repo = repo

    async def put_asset(self, ctx: TenantContext, doc: dict[str, Any]) -> None:
        now = iso()
        body = {**doc, "type": ASSET_TYPE, "updatedAt": now}
        body.setdefault("createdAt", now)
        await self.repo.put_doc(ctx, body)

    async def get_asset(self, ctx: TenantContext, asset_id: str) -> dict[str, Any] | None:
        doc = await self.repo.get_doc(ctx, asset_id, ASSET_TYPE)
        if doc is None or doc.get("tenantId") not in (None, ctx.tenant_id):
            return None
        return doc

    async def run_assets(self, ctx: TenantContext, run_id: str) -> list[dict[str, Any]]:
        docs = await self.repo.list_run_docs(ctx, run_id, ASSET_TYPE)
        return sorted(docs, key=lambda d: (d.get("channelId") or "", d.get("id") or ""))

    async def get_export(self, ctx: TenantContext, run_id: str) -> dict[str, Any] | None:
        return await self.repo.get_doc(ctx, export_id(run_id), EXPORT_TYPE)

    async def put_export(self, ctx: TenantContext, doc: dict[str, Any]) -> None:
        await self.repo.put_doc(ctx, {**doc, "type": EXPORT_TYPE, "id": export_id(doc["runId"])})

    async def run_result(self, ctx: TenantContext, run_id: str) -> dict[str, Any] | None:
        docs = await self.repo.list_run_docs(ctx, run_id, RESULT_TYPE)
        return max(docs, key=lambda d: d.get("createdAt") or "") if docs else None

    async def run_docs(
        self, ctx: TenantContext, run_id: str, doc_type: str
    ) -> list[dict[str, Any]]:
        return await self.repo.list_run_docs(ctx, run_id, doc_type)
