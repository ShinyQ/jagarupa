"""Voice brief persistence (T014, data-model sections 1 and 3).

Drafts live in Cosmos `voice_briefs` (HPK `/tenantId,/id`, container `defaultTtl` 86400 s, so a
draft disappears 24 h after its last write at the latest; reads also filter on `expiresAt`). The
per-tenant daily transcription counter is a small document in the same container (TTL applies).
Consent is a `voice_consent` document in `tenants` (HPK `/tenantId`). Every call is scoped by the
`TenantContext`: tenant from the context and, for drafts and consent, the caller's user.
"""

from __future__ import annotations

import hashlib
from typing import TYPE_CHECKING, Any, Protocol

from app.db.cosmos import clean, hpk

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

    from app.tenancy.context import TenantContext

DRAFT_TYPE = "voice_brief"
COUNTER_TYPE = "voice_daily_count"
CONSENT_TYPE = "voice_consent"


def consent_id(user_id: str) -> str:
    return "vcn-" + hashlib.sha256(user_id.encode("utf-8")).hexdigest()[:24]


def counter_id(day: str) -> str:
    return "vcount-" + day.replace("-", "")


def remaining_ttl(doc: dict[str, Any]) -> int:
    """Per-item TTL so a draft expires 24 h after creation even when it is written again later
    (the container `defaultTtl` counts from the last write)."""
    from datetime import UTC, datetime

    expires = doc.get("expiresAt")
    if not expires:
        return 86400
    left = datetime.fromisoformat(str(expires).replace("Z", "+00:00")) - datetime.now(UTC)
    return max(1, int(left.total_seconds()))


def owned(ctx: TenantContext, doc: dict[str, Any] | None) -> bool:
    return (
        doc is not None
        and doc.get("type") == DRAFT_TYPE
        and doc.get("tenantId") == ctx.tenant_id
        and doc.get("userId") == ctx.user_id
    )


class VoiceRepository(Protocol):
    async def create(self, ctx: TenantContext, doc: dict[str, Any]) -> None: ...

    async def get(self, ctx: TenantContext, voice_brief_id: str) -> dict[str, Any] | None:
        """The caller's draft (same tenant and user) or None."""

    async def replace(self, ctx: TenantContext, doc: dict[str, Any]) -> None: ...

    async def delete(self, ctx: TenantContext, voice_brief_id: str) -> None: ...

    async def list_for_user(self, ctx: TenantContext) -> list[dict[str, Any]]:
        """The caller's drafts, newest first."""

    async def daily_count(self, ctx: TenantContext, day: str) -> int: ...

    async def increment_daily(self, ctx: TenantContext, day: str) -> int: ...

    async def get_consent(self, ctx: TenantContext) -> dict[str, Any] | None: ...

    async def put_consent(self, ctx: TenantContext, doc: dict[str, Any]) -> None: ...


class CosmosVoiceRepository:
    def __init__(self, drafts: ContainerProxy, tenants: ContainerProxy) -> None:
        self._c = drafts
        self._t = tenants

    async def create(self, ctx: TenantContext, doc: dict[str, Any]) -> None:
        await self._c.create_item(
            {
                **doc,
                "tenantId": ctx.tenant_id,
                "userId": ctx.user_id,
                "type": DRAFT_TYPE,
                "ttl": remaining_ttl(doc),
            }
        )

    async def get(self, ctx: TenantContext, voice_brief_id: str) -> dict[str, Any] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            doc = await self._c.read_item(
                voice_brief_id, partition_key=hpk(ctx.tenant_id, voice_brief_id)
            )
        except CosmosResourceNotFoundError:
            return None
        return clean(doc) if owned(ctx, doc) else None

    async def replace(self, ctx: TenantContext, doc: dict[str, Any]) -> None:
        body = {k: v for k, v in doc.items() if k != "_etag"}
        body.update(
            tenantId=ctx.tenant_id, userId=ctx.user_id, type=DRAFT_TYPE, ttl=remaining_ttl(doc)
        )
        await self._c.replace_item(doc["id"], body)

    async def delete(self, ctx: TenantContext, voice_brief_id: str) -> None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            await self._c.delete_item(
                voice_brief_id, partition_key=hpk(ctx.tenant_id, voice_brief_id)
            )
        except CosmosResourceNotFoundError:
            return

    async def list_for_user(self, ctx: TenantContext) -> list[dict[str, Any]]:
        items = self._c.query_items(
            "SELECT * FROM c WHERE c.tenantId = @t AND c.userId = @u AND c.type = @k "
            "ORDER BY c.createdAt DESC",
            parameters=[
                {"name": "@t", "value": ctx.tenant_id},
                {"name": "@u", "value": ctx.user_id},
                {"name": "@k", "value": DRAFT_TYPE},
            ],
            partition_key=[ctx.tenant_id],
        )
        return [clean(doc) async for doc in items]

    async def daily_count(self, ctx: TenantContext, day: str) -> int:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        item_id = counter_id(day)
        try:
            doc = await self._c.read_item(item_id, partition_key=hpk(ctx.tenant_id, item_id))
        except CosmosResourceNotFoundError:
            return 0
        return int(doc.get("count") or 0)

    async def increment_daily(self, ctx: TenantContext, day: str) -> int:
        item_id = counter_id(day)
        count = await self.daily_count(ctx, day) + 1
        await self._c.upsert_item(
            {
                "id": item_id,
                "tenantId": ctx.tenant_id,
                "type": COUNTER_TYPE,
                "day": day,
                "count": count,
            }
        )
        return count

    async def get_consent(self, ctx: TenantContext) -> dict[str, Any] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            doc = await self._t.read_item(consent_id(ctx.user_id), partition_key=ctx.tenant_id)
        except CosmosResourceNotFoundError:
            return None
        if doc.get("type") != CONSENT_TYPE or doc.get("userId") != ctx.user_id:
            return None
        return clean(doc)

    async def put_consent(self, ctx: TenantContext, doc: dict[str, Any]) -> None:
        body = {k: v for k, v in doc.items() if k != "_etag"}
        body.update(
            id=consent_id(ctx.user_id),
            tenantId=ctx.tenant_id,
            userId=ctx.user_id,
            type=CONSENT_TYPE,
        )
        await self._t.upsert_item(body)
