"""Generation records (FR-051, research R11): `image_generation` documents in the `runs`
container (HPK `/tenantId,/id`), queried by run within the tenant partition only."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

from app.db.cosmos import clean, hpk

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

    from app.tenancy.context import TenantContext

DOC_TYPE = "image_generation"


class GenerationRepository(Protocol):
    async def create(self, ctx: TenantContext, doc: dict[str, Any]) -> None: ...

    async def update(self, ctx: TenantContext, doc: dict[str, Any]) -> None: ...

    async def get(self, ctx: TenantContext, generation_id: str) -> dict[str, Any] | None: ...

    async def list_for_run(self, ctx: TenantContext, run_id: str) -> list[dict[str, Any]]: ...


def _check(ctx: TenantContext, doc: dict[str, Any]) -> None:
    if doc.get("tenantId") != ctx.tenant_id or doc.get("type") != DOC_TYPE:
        raise ValueError("generation tenant does not match context")


class CosmosGenerationRepository:
    def __init__(self, container: ContainerProxy) -> None:
        self._c = container

    async def create(self, ctx: TenantContext, doc: dict[str, Any]) -> None:
        _check(ctx, doc)
        await self._c.create_item(doc)

    async def update(self, ctx: TenantContext, doc: dict[str, Any]) -> None:
        _check(ctx, doc)
        await self._c.upsert_item(doc)

    async def get(self, ctx: TenantContext, generation_id: str) -> dict[str, Any] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            doc = await self._c.read_item(
                generation_id, partition_key=hpk(ctx.tenant_id, generation_id)
            )
        except CosmosResourceNotFoundError:
            return None
        doc = clean(doc)
        if doc.get("type") != DOC_TYPE or doc.get("tenantId") != ctx.tenant_id:
            return None
        return doc

    async def list_for_run(self, ctx: TenantContext, run_id: str) -> list[dict[str, Any]]:
        items = self._c.query_items(
            "SELECT * FROM c WHERE c.tenantId = @t AND c.type = @k AND c.runId = @r "
            "ORDER BY c.createdAt ASC",
            parameters=[
                {"name": "@t", "value": ctx.tenant_id},
                {"name": "@k", "value": DOC_TYPE},
                {"name": "@r", "value": run_id},
            ],
            partition_key=[ctx.tenant_id],
        )
        return [clean(doc) async for doc in items]
