"""Audit container access (research R17): create-only entries, point reads and ordered scans.

The only replaceable document is the per-tenant chain head (`id: chain-head`), replaced with an
etag by `AuditService` and by verification. There is no update or delete path for entries or
asset audit records; a contract test fails the build when one appears outside `put_head`.
Every call is keyed by the context tenant (HPK `/tenantId,/id`).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

from app.db.cosmos import clean, hpk
from app.db.errors import Conflict, PreconditionFailed

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

    from app.tenancy.context import TenantContext

HEAD_ID = "chain-head"
HEAD_TYPE = "audit_chain_head"
RECORD_TYPE = "asset_audit_record"
SCAN_PAGE = 500

RECORD_SUMMARY_SQL = (
    "SELECT c.id, c.seq, c.sealedAt, c.brand, c.asset.channelId AS channelId,"
    " c.request.approvalId AS approvalId, c.run.runId AS runId, c.decisions, c.clearances,"
    " c.guardian.final.findings AS findings FROM c WHERE c.tenantId = @t AND c.type = @k"
)


class AuditRepository(Protocol):
    async def add(self, ctx: TenantContext, entry: dict[str, Any]) -> None:
        """Create-only; raises `Conflict` when the id exists."""

    async def list(self, ctx: TenantContext, limit: int = 50) -> list[dict[str, Any]]: ...

    async def get(self, ctx: TenantContext, entry_id: str) -> dict[str, Any] | None: ...

    async def get_head(self, ctx: TenantContext) -> tuple[dict[str, Any], str] | None: ...

    async def put_head(self, ctx: TenantContext, head: dict[str, Any], etag: str | None) -> str:
        """Create when `etag` is None (Conflict if it exists), else replace with if-match
        (`PreconditionFailed` on a stale etag). Returns the new etag."""

    async def max_seq(self, ctx: TenantContext) -> int: ...

    async def by_seq(
        self, ctx: TenantContext, from_seq: int, to_seq: int | None = None
    ) -> list[dict[str, Any]]:
        """Chained entries with `from_seq <= seq <= to_seq`, ordered by seq (at most 500)."""

    async def unchained(self, ctx: TenantContext) -> list[dict[str, Any]]:
        """Entries written before the chain existed, ordered by `(createdAt, id)`."""

    async def latest_checkpoint(self, ctx: TenantContext) -> dict[str, Any] | None: ...

    async def record_summaries(self, ctx: TenantContext) -> list[dict[str, Any]]:
        """Projection of every asset audit record of the tenant (summary fields only)."""

    async def records_for(self, ctx: TenantContext, approval_id: str) -> list[dict[str, Any]]:
        """Full asset audit records sealed for one approval request."""


def _body(doc: dict[str, Any]) -> dict[str, Any]:
    body = clean(doc)
    body.pop("_etag", None)
    return body


class CosmosAuditRepository:
    def __init__(self, container: ContainerProxy) -> None:
        self._c = container

    async def _query(
        self, ctx: TenantContext, sql: str, params: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        items = self._c.query_items(
            sql,
            parameters=[{"name": "@t", "value": ctx.tenant_id}, *params],
            partition_key=[ctx.tenant_id],
        )
        return [_body(doc) async for doc in items]

    async def add(self, ctx: TenantContext, entry: dict[str, Any]) -> None:
        from azure.cosmos.exceptions import CosmosResourceExistsError

        try:
            await self._c.create_item({**entry, "tenantId": ctx.tenant_id})
        except CosmosResourceExistsError as exc:
            raise Conflict(entry.get("id")) from exc

    async def list(self, ctx: TenantContext, limit: int = 50) -> list[dict[str, Any]]:
        items = self._c.query_items(
            "SELECT TOP @n * FROM c WHERE c.tenantId = @t AND c.type = 'audit_entry'"
            " ORDER BY c.createdAt DESC",
            parameters=[{"name": "@n", "value": limit}, {"name": "@t", "value": ctx.tenant_id}],
            partition_key=[ctx.tenant_id],
        )
        return [_body(doc) async for doc in items]

    async def get(self, ctx: TenantContext, entry_id: str) -> dict[str, Any] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            doc = await self._c.read_item(entry_id, partition_key=hpk(ctx.tenant_id, entry_id))
        except CosmosResourceNotFoundError:
            return None
        return _body(doc) if doc.get("tenantId") == ctx.tenant_id else None

    async def get_head(self, ctx: TenantContext) -> tuple[dict[str, Any], str] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            doc = await self._c.read_item(HEAD_ID, partition_key=hpk(ctx.tenant_id, HEAD_ID))
        except CosmosResourceNotFoundError:
            return None
        body = clean(doc)
        return body, str(body.pop("_etag", ""))

    async def put_head(self, ctx: TenantContext, head: dict[str, Any], etag: str | None) -> str:
        from azure.core import MatchConditions
        from azure.cosmos.exceptions import (
            CosmosAccessConditionFailedError,
            CosmosResourceExistsError,
        )

        body = {**head, "id": HEAD_ID, "type": HEAD_TYPE, "tenantId": ctx.tenant_id}
        try:
            if etag is None:
                saved = await self._c.create_item(body)
            else:
                # The chain head is the only replaceable document in the audit container.
                saved = await self._c.replace_item(
                    HEAD_ID, body, etag=etag, match_condition=MatchConditions.IfNotModified
                )
        except CosmosResourceExistsError as exc:
            raise Conflict(HEAD_ID) from exc
        except CosmosAccessConditionFailedError as exc:
            raise PreconditionFailed(HEAD_ID) from exc
        return str(saved.get("_etag", ""))

    async def max_seq(self, ctx: TenantContext) -> int:
        # `SELECT VALUE` yields scalars, so the rows bypass `_body` (dict cleaning).
        items = self._c.query_items(
            "SELECT VALUE MAX(c.seq) FROM c WHERE c.tenantId = @t AND IS_NUMBER(c.seq)"
            " AND c.type != 'audit_chain_head'",
            parameters=[{"name": "@t", "value": ctx.tenant_id}],
            partition_key=[ctx.tenant_id],
        )
        rows = [row async for row in items]
        value = rows[0] if rows else None
        return int(value) if isinstance(value, int | float) else 0

    async def by_seq(
        self, ctx: TenantContext, from_seq: int, to_seq: int | None = None
    ) -> list[dict[str, Any]]:
        upper = to_seq if to_seq is not None else from_seq + SCAN_PAGE - 1
        return await self._query(
            ctx,
            "SELECT * FROM c WHERE c.tenantId = @t AND IS_NUMBER(c.seq)"
            " AND c.type != 'audit_chain_head' AND c.seq >= @a AND c.seq <= @b ORDER BY c.seq",
            [{"name": "@a", "value": from_seq}, {"name": "@b", "value": upper}],
        )

    async def unchained(self, ctx: TenantContext) -> list[dict[str, Any]]:
        rows = await self._query(
            ctx,
            "SELECT * FROM c WHERE c.tenantId = @t AND c.type = 'audit_entry'"
            " AND NOT IS_DEFINED(c.seq)",
            [],
        )
        return sorted(rows, key=lambda d: (str(d.get("createdAt") or ""), str(d.get("id"))))

    async def latest_checkpoint(self, ctx: TenantContext) -> dict[str, Any] | None:
        rows = await self._query(
            ctx,
            "SELECT TOP 1 * FROM c WHERE c.tenantId = @t AND c.action = 'chain.checkpoint'"
            " ORDER BY c.seq DESC",
            [],
        )
        return rows[0] if rows else None

    async def record_summaries(self, ctx: TenantContext) -> list[dict[str, Any]]:
        return await self._query(ctx, RECORD_SUMMARY_SQL, [{"name": "@k", "value": RECORD_TYPE}])

    async def records_for(self, ctx: TenantContext, approval_id: str) -> list[dict[str, Any]]:
        rows = await self._query(
            ctx,
            "SELECT * FROM c WHERE c.tenantId = @t AND c.type = @k AND c.request.approvalId = @a",
            [{"name": "@k", "value": RECORD_TYPE}, {"name": "@a", "value": approval_id}],
        )
        return sorted(rows, key=lambda d: int(d.get("seq") or 0))
