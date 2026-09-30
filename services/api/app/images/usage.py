"""Image usage entries (FR-054, research R11): `image_usage` documents in `usage_ledger`, append
only, next to the 001 credit entries. They never move credits (only 001 reserve and settle do)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

from app.core.ids import iso, ulid
from app.db.cosmos import clean

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

    from app.tenancy.context import TenantContext

DOC_TYPE = "image_usage"


class UsageRepository(Protocol):
    async def add(self, ctx: TenantContext, entry: dict[str, Any]) -> None: ...

    async def list_for_run(self, ctx: TenantContext, run_id: str) -> list[dict[str, Any]]: ...


def usage_entry(
    *,
    run_id: str,
    generation_id: str,
    engine_id: str,
    operation: str,
    quality: str,
    requested: dict[str, int],
    units: dict[str, Any],
    content_safety_calls: int,
    cost_usd: float,
    credits: float,
    price_table_version: str,
) -> dict[str, Any]:
    return {
        "id": f"iu-{ulid()}",
        "type": DOC_TYPE,
        "runId": run_id,
        "generationId": generation_id,
        "engineId": engine_id,
        "operation": operation,
        "quality": quality,
        "requested": requested,
        "units": units,
        "contentSafetyCalls": content_safety_calls,
        "costUsd": round(cost_usd, 6),
        "credits": credits,
        "priceTableVersion": price_table_version,
        "createdAt": iso(),
    }


class CosmosUsageRepository:
    def __init__(self, container: ContainerProxy) -> None:
        self._c = container

    async def add(self, ctx: TenantContext, entry: dict[str, Any]) -> None:
        await self._c.create_item({**entry, "tenantId": ctx.tenant_id})

    async def list_for_run(self, ctx: TenantContext, run_id: str) -> list[dict[str, Any]]:
        items = self._c.query_items(
            "SELECT * FROM c WHERE c.tenantId = @t AND c.type = @k AND c.runId = @r",
            parameters=[
                {"name": "@t", "value": ctx.tenant_id},
                {"name": "@k", "value": DOC_TYPE},
                {"name": "@r", "value": run_id},
            ],
            partition_key=[ctx.tenant_id],
        )
        return [clean(doc) async for doc in items]
