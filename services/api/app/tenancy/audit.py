"""Audit record (FR-063): tenant creation, settings changes, demo refusals, G1 blocks.

Stored in `audit` (HPK `/tenantId,/id`). Writing never breaks the caller: failures are logged.
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING, Any, Protocol

from app.core.ids import iso, ulid

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

AUDIT_ACTIONS = {
    "tenant.created",
    "settings.updated",
    "demo.refused",
    "g1.blocked",
    "library.asset_deleted",
    "library.consent_changed",
    "library.asset_quarantined",
    "library.safety_confirmed",
    "library.sku_merged",
    "library.sku_split",
    "library.duplicate_overridden",
    "brand.kit_confirmed",
    "brand.kit_rolled_back",
    "brand.draft_discarded",
    "brand.regulated_updated",
    "brand.autostart_triggered",
    "image.safety_flagged",
    "image.safety_discarded",
    "campaign.run_completed",
    "campaign.pick",
    "campaign.replay_pinned",
    "campaign.replay_unpinned",
    "guardian.evaluated",
    "safety.g3_dropped",
    # 011 campaign library and MCP
    "final_asset.saved",
    "campaign.style_refs_used",
    "mcp.tenant_key_rotated",
    # 009 composer and listing pack export
    "composer.asset_composed",
    "listing_pack.download",
    "listing_pack.download_zip",
    "listing_pack.share_started",
    # 015 voice brief
    "voice.consent_granted",
    "voice.consent_withdrawn",
    "voice.input_blocked",
    "rules.major_confirmed",
    "plan.confirmed",
    "plan.edited",
    "plan.cancelled",
    "plan.item_cancelled",
}


class AuditRepository(Protocol):
    async def add(self, ctx: TenantContext, entry: dict[str, Any]) -> None: ...

    async def list(self, ctx: TenantContext, limit: int = 50) -> list[dict[str, Any]]: ...


class CosmosAuditRepository:
    def __init__(self, container: ContainerProxy) -> None:
        self._c = container

    async def add(self, ctx: TenantContext, entry: dict[str, Any]) -> None:
        await self._c.create_item({**entry, "tenantId": ctx.tenant_id})

    async def list(self, ctx: TenantContext, limit: int = 50) -> list[dict[str, Any]]:
        items = self._c.query_items(
            "SELECT TOP @n * FROM c WHERE c.tenantId = @t ORDER BY c.createdAt DESC",
            parameters=[{"name": "@n", "value": limit}, {"name": "@t", "value": ctx.tenant_id}],
            partition_key=[ctx.tenant_id],
        )
        return [doc async for doc in items]


class AuditWriter:
    def __init__(self, repo: AuditRepository) -> None:
        self._repo = repo

    async def record(
        self,
        ctx: TenantContext,
        action: str,
        target: str,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
        actor_provider: str | None = None,
    ) -> None:
        if action not in AUDIT_ACTIONS:
            raise ValueError(f"Unknown audit action {action}")
        entry = {
            "id": f"a-{ulid()}",
            "type": "audit_entry",
            "tenantId": ctx.tenant_id,
            "actor": ctx.user_id,
            "actorProvider": actor_provider
            or ("system" if ctx.system else ("demo" if ctx.demo else "entra")),
            "demo": ctx.demo,
            "action": action,
            "target": target,
            "before": before,
            "after": after,
            "requestId": ctx.request_id,
            "createdAt": iso(),
        }
        try:
            await self._repo.add(ctx, entry)
        except Exception:  # noqa: BLE001 - audit must not break the request
            logger.exception("Audit write failed (action=%s)", action)
