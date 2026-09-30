"""Approval documents in `jr/approvals` (T020, data-model sections 1, 2 and 5).

`approval_request` (`ap-<ulid>`) and `notification` (`n-<ulid>`) live in the tenant partition
(HPK `/tenantId,/id`); every read is keyed by the context tenant so another tenant's document is
indistinguishable from a missing one. Requests are written with the doc etag (optimistic
concurrency); the create is idempotent per result because the request id derives from the
result id.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

from app.db.cosmos import clean, hpk
from app.db.errors import Conflict, PreconditionFailed

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

    from app.tenancy.context import TenantContext

REQUEST_TYPE = "approval_request"
NOTIFICATION_TYPE = "notification"


def approval_id_for(result_id: str) -> str:
    """Deterministic request id per result (`cr-X` -> `ap-X`): one request per result."""
    return "ap-" + result_id.split("-", 1)[1]


class ApprovalRepository(Protocol):
    async def get(
        self, ctx: TenantContext, approval_id: str
    ) -> tuple[dict[str, Any], str] | None: ...

    async def by_run(self, ctx: TenantContext, run_id: str) -> tuple[dict[str, Any], str] | None:
        """Latest request of a run (by `createdAt`)."""

    async def create(self, ctx: TenantContext, doc: dict[str, Any]) -> str:
        """Create-only (`Conflict` when the id exists); returns the etag."""

    async def replace(self, ctx: TenantContext, doc: dict[str, Any], etag: str) -> str:
        """If-match replace (`PreconditionFailed` on a stale etag); returns the new etag."""

    async def list_indexing(self, ctx: TenantContext) -> list[dict[str, Any]]:
        """Approved requests whose library indexing is `pending` (restart resume)."""

    async def put_notification(self, ctx: TenantContext, doc: dict[str, Any]) -> None: ...

    async def get_notification(
        self, ctx: TenantContext, notification_id: str
    ) -> dict[str, Any] | None: ...

    async def list_notifications(
        self, ctx: TenantContext, recipient_id: str, since: str
    ) -> list[dict[str, Any]]:
        """Notifications of one person (or addressed to the tenant owner role when the caller is
        an owner) in the tenant created at or after `since`, newest first."""


def _split(doc: dict[str, Any]) -> tuple[dict[str, Any], str]:
    body = clean(doc)
    etag = str(body.pop("_etag", ""))
    return body, etag


class CosmosApprovalRepository:
    def __init__(self, container: ContainerProxy) -> None:
        self._c = container

    async def _query(
        self, ctx: TenantContext, sql: str, params: list[dict[str, Any]]
    ) -> list[tuple[dict[str, Any], str]]:
        items = self._c.query_items(
            sql,
            parameters=[{"name": "@t", "value": ctx.tenant_id}, *params],
            partition_key=[ctx.tenant_id],
        )
        return [_split(doc) async for doc in items]

    async def get(self, ctx: TenantContext, approval_id: str) -> tuple[dict[str, Any], str] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            doc = await self._c.read_item(
                approval_id, partition_key=hpk(ctx.tenant_id, approval_id)
            )
        except CosmosResourceNotFoundError:
            return None
        if doc.get("tenantId") != ctx.tenant_id or doc.get("type") != REQUEST_TYPE:
            return None
        return _split(doc)

    async def by_run(self, ctx: TenantContext, run_id: str) -> tuple[dict[str, Any], str] | None:
        rows = await self._query(
            ctx,
            "SELECT * FROM c WHERE c.tenantId = @t AND c.type = @k AND c.runId = @r",
            [{"name": "@k", "value": REQUEST_TYPE}, {"name": "@r", "value": run_id}],
        )
        return max(rows, key=lambda r: str(r[0].get("createdAt") or "")) if rows else None

    async def create(self, ctx: TenantContext, doc: dict[str, Any]) -> str:
        from azure.cosmos.exceptions import CosmosResourceExistsError

        body = {**doc, "type": REQUEST_TYPE, "tenantId": ctx.tenant_id}
        try:
            saved = await self._c.create_item(body)
        except CosmosResourceExistsError as exc:
            raise Conflict(doc["id"]) from exc
        return str(saved.get("_etag", ""))

    async def replace(self, ctx: TenantContext, doc: dict[str, Any], etag: str) -> str:
        from azure.core import MatchConditions
        from azure.cosmos.exceptions import CosmosAccessConditionFailedError

        body = {**doc, "type": REQUEST_TYPE, "tenantId": ctx.tenant_id}
        try:
            saved = await self._c.replace_item(
                doc["id"], body, etag=etag, match_condition=MatchConditions.IfNotModified
            )
        except CosmosAccessConditionFailedError as exc:
            raise PreconditionFailed(doc["id"]) from exc
        return str(saved.get("_etag", ""))

    async def list_indexing(self, ctx: TenantContext) -> list[dict[str, Any]]:
        rows = await self._query(
            ctx,
            "SELECT * FROM c WHERE c.tenantId = @t AND c.type = @k"
            " AND c.state = 'approved' AND c.libraryIndexing = 'pending'",
            [{"name": "@k", "value": REQUEST_TYPE}],
        )
        return [r[0] for r in rows]

    async def put_notification(self, ctx: TenantContext, doc: dict[str, Any]) -> None:
        await self._c.upsert_item({**doc, "type": NOTIFICATION_TYPE, "tenantId": ctx.tenant_id})

    async def get_notification(
        self, ctx: TenantContext, notification_id: str
    ) -> dict[str, Any] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            doc = await self._c.read_item(
                notification_id, partition_key=hpk(ctx.tenant_id, notification_id)
            )
        except CosmosResourceNotFoundError:
            return None
        if doc.get("tenantId") != ctx.tenant_id or doc.get("type") != NOTIFICATION_TYPE:
            return None
        return _split(doc)[0]

    async def list_notifications(
        self, ctx: TenantContext, recipient_id: str, since: str
    ) -> list[dict[str, Any]]:
        recipients = [recipient_id]
        if "owner" in ctx.roles:
            recipients.append("role:owner")
        rows = await self._query(
            ctx,
            "SELECT * FROM c WHERE c.tenantId = @t AND c.type = @k"
            " AND ARRAY_CONTAINS(@p, c.recipientId) AND c.createdAt >= @s",
            [
                {"name": "@k", "value": NOTIFICATION_TYPE},
                {"name": "@p", "value": recipients},
                {"name": "@s", "value": since},
            ],
        )
        return sorted((r[0] for r in rows), key=lambda d: str(d.get("createdAt")), reverse=True)
