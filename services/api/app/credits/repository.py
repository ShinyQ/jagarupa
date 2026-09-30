"""Credit ledger storage (`usage_ledger`, HPK `/tenantId,/id`)."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

from app.db.cosmos import clean, hpk
from app.db.errors import Conflict, PreconditionFailed

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

    from app.tenancy.context import TenantContext

BALANCE_ID = "balance"


class LedgerRepository(Protocol):
    async def get_balance(self, ctx: TenantContext) -> dict[str, Any] | None:
        """Balance doc including `_etag`, or None."""

    async def create_balance(self, ctx: TenantContext, doc: dict[str, Any]) -> None:
        """Raise Conflict if it exists."""

    async def replace_balance(self, ctx: TenantContext, doc: dict[str, Any], etag: str) -> None:
        """Raise PreconditionFailed when the ETag no longer matches."""

    async def add_entry(self, ctx: TenantContext, entry: dict[str, Any]) -> None: ...

    async def list_entries(
        self, ctx: TenantContext, limit: int = 20, run_id: str | None = None
    ) -> list[dict[str, Any]]: ...


class CosmosLedgerRepository:
    def __init__(self, container: ContainerProxy) -> None:
        self._c = container

    async def get_balance(self, ctx: TenantContext) -> dict[str, Any] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            return clean(
                await self._c.read_item(BALANCE_ID, partition_key=hpk(ctx.tenant_id, BALANCE_ID))
            )
        except CosmosResourceNotFoundError:
            return None

    async def create_balance(self, ctx: TenantContext, doc: dict[str, Any]) -> None:
        from azure.cosmos.exceptions import CosmosResourceExistsError

        try:
            await self._c.create_item({**doc, "tenantId": ctx.tenant_id, "id": BALANCE_ID})
        except CosmosResourceExistsError as exc:
            raise Conflict(BALANCE_ID) from exc

    async def replace_balance(self, ctx: TenantContext, doc: dict[str, Any], etag: str) -> None:
        from azure.core import MatchConditions
        from azure.cosmos.exceptions import CosmosAccessConditionFailedError

        body = {k: v for k, v in doc.items() if k != "_etag"}
        body.update({"tenantId": ctx.tenant_id, "id": BALANCE_ID})
        try:
            await self._c.replace_item(
                BALANCE_ID, body, etag=etag, match_condition=MatchConditions.IfNotModified
            )
        except CosmosAccessConditionFailedError as exc:
            raise PreconditionFailed(BALANCE_ID) from exc

    async def add_entry(self, ctx: TenantContext, entry: dict[str, Any]) -> None:
        await self._c.create_item({**entry, "tenantId": ctx.tenant_id})

    async def list_entries(
        self, ctx: TenantContext, limit: int = 20, run_id: str | None = None
    ) -> list[dict[str, Any]]:
        query = "SELECT TOP @n * FROM c WHERE c.tenantId = @t AND c.type = 'credit_entry'"
        params: list[dict[str, Any]] = [
            {"name": "@n", "value": limit},
            {"name": "@t", "value": ctx.tenant_id},
        ]
        if run_id:
            query += " AND c.runId = @r"
            params.append({"name": "@r", "value": run_id})
        query += " ORDER BY c.createdAt DESC"
        items = self._c.query_items(query, parameters=params, partition_key=[ctx.tenant_id])
        return [clean(doc) async for doc in items]
