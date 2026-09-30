"""Planner documents (feature 014, data-model sections 3 to 5, research R4).

- `campaign_plan` (`pl-`) in `jr/runs` (HPK `/tenantId,/id`), items embedded, `_etag` optimistic
  concurrency (`PreconditionFailed` maps to `PLAN_STALE`).
- `planner_settings` (id `planner-settings`) and `custom_moment` (`cm-`) in `jr/tenants`
  (partition `/tenantId`).

Every tenant operation takes the `TenantContext` first and keys by `ctx.tenant_id`; reads re-check
the tenant so another tenant's document is simply not found. `system_` methods are the dispatcher
and reminder scans (cross-partition, ids only; plan Complexity Tracking).
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

from app.db.cosmos import clean, hpk
from app.db.errors import Conflict, PreconditionFailed

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

    from app.tenancy.context import TenantContext

PLAN_TYPE = "campaign_plan"
SETTINGS_TYPE = "planner_settings"
SETTINGS_ID = "planner-settings"
CUSTOM_TYPE = "custom_moment"

Doc = dict[str, Any]


def own(ctx: TenantContext, doc: Doc) -> Doc:
    tenant = doc.get("tenantId")
    if tenant is not None and tenant != ctx.tenant_id:
        raise ValueError("document tenant does not match context")
    return {**doc, "tenantId": ctx.tenant_id}


class PlannerRepository(Protocol):
    async def get_plan(self, ctx: TenantContext, plan_id: str) -> tuple[Doc, str] | None: ...

    async def create_plan(self, ctx: TenantContext, doc: Doc) -> str: ...

    async def replace_plan(self, ctx: TenantContext, doc: Doc, etag: str) -> str:
        """Replace with If-Match; raise PreconditionFailed when the etag changed."""

    async def delete_plan(self, ctx: TenantContext, plan_id: str, etag: str) -> None: ...

    async def list_plans(
        self, ctx: TenantContext, state: str | None = None
    ) -> list[tuple[Doc, str]]:
        """Plans of the tenant, newest first (max 50)."""

    async def get_settings(self, ctx: TenantContext) -> tuple[Doc, str] | None: ...

    async def put_settings(self, ctx: TenantContext, doc: Doc, if_match: str | None) -> str: ...

    async def list_custom(self, ctx: TenantContext) -> list[Doc]: ...

    async def get_custom(self, ctx: TenantContext, custom_id: str) -> Doc | None: ...

    async def put_custom(self, ctx: TenantContext, doc: Doc) -> None: ...

    async def delete_custom(self, ctx: TenantContext, custom_id: str) -> None: ...

    async def system_due_plans(self, now_iso: str) -> list[tuple[str, str]]:
        """(tenantId, planId) of active plans with `nextDueAt <= now`, earliest first."""

    async def system_active_plans(self) -> list[tuple[str, str]]:
        """(tenantId, planId) of every active plan (reconciliation and reminders)."""

    async def system_reminder_tenants(self) -> list[str]:
        """Active seller tenants and tenants with an active plan (reminder job, research R14)."""


class CosmosPlannerRepository:
    def __init__(self, runs: ContainerProxy, tenants: ContainerProxy) -> None:
        self._runs = runs
        self._tenants = tenants

    # Plans -------------------------------------------------------------------------------------

    async def get_plan(self, ctx: TenantContext, plan_id: str) -> tuple[Doc, str] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            doc = await self._runs.read_item(plan_id, partition_key=hpk(ctx.tenant_id, plan_id))
        except CosmosResourceNotFoundError:
            return None
        body = clean(doc)
        etag = str(body.pop("_etag", ""))
        if body.get("tenantId") != ctx.tenant_id or body.get("type") != PLAN_TYPE:
            return None
        return body, etag

    async def create_plan(self, ctx: TenantContext, doc: Doc) -> str:
        from azure.cosmos.exceptions import CosmosResourceExistsError

        try:
            saved = await self._runs.create_item(own(ctx, {**doc, "type": PLAN_TYPE}))
        except CosmosResourceExistsError as exc:
            raise Conflict(doc["id"]) from exc
        return str(saved.get("_etag", ""))

    async def replace_plan(self, ctx: TenantContext, doc: Doc, etag: str) -> str:
        from azure.core import MatchConditions
        from azure.cosmos.exceptions import (
            CosmosAccessConditionFailedError,
            CosmosResourceNotFoundError,
        )

        body = own(ctx, {**doc, "type": PLAN_TYPE})
        body.pop("_etag", None)
        try:
            saved = await self._runs.replace_item(
                body["id"], body, etag=etag, match_condition=MatchConditions.IfNotModified
            )
        except (CosmosAccessConditionFailedError, CosmosResourceNotFoundError) as exc:
            raise PreconditionFailed(body["id"]) from exc
        return str(saved.get("_etag", ""))

    async def delete_plan(self, ctx: TenantContext, plan_id: str, etag: str) -> None:
        from azure.core import MatchConditions
        from azure.cosmos.exceptions import (
            CosmosAccessConditionFailedError,
            CosmosResourceNotFoundError,
        )

        try:
            await self._runs.delete_item(
                plan_id,
                partition_key=hpk(ctx.tenant_id, plan_id),
                etag=etag,
                match_condition=MatchConditions.IfNotModified,
            )
        except CosmosResourceNotFoundError:
            return
        except CosmosAccessConditionFailedError as exc:
            raise PreconditionFailed(plan_id) from exc

    async def list_plans(
        self, ctx: TenantContext, state: str | None = None
    ) -> list[tuple[Doc, str]]:
        sql = "SELECT TOP 50 * FROM c WHERE c.tenantId = @t AND c.type = @k"
        params: list[dict[str, Any]] = [
            {"name": "@t", "value": ctx.tenant_id},
            {"name": "@k", "value": PLAN_TYPE},
        ]
        if state:
            sql += " AND c.state = @s"
            params.append({"name": "@s", "value": state})
        sql += " ORDER BY c.createdAt DESC"
        items = self._runs.query_items(sql, parameters=params, partition_key=[ctx.tenant_id])
        out = []
        async for doc in items:
            body = clean(doc)
            etag = str(body.pop("_etag", ""))
            if body.get("tenantId") == ctx.tenant_id:
                out.append((body, etag))
        return out

    # Settings and custom moments ---------------------------------------------------------------

    async def _read_tenant_doc(self, ctx: TenantContext, item_id: str, kind: str) -> Doc | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            doc = await self._tenants.read_item(item_id, partition_key=ctx.tenant_id)
        except CosmosResourceNotFoundError:
            return None
        body = clean(doc)
        if body.get("tenantId") != ctx.tenant_id or body.get("type") != kind:
            return None
        return body

    async def get_settings(self, ctx: TenantContext) -> tuple[Doc, str] | None:
        body = await self._read_tenant_doc(ctx, SETTINGS_ID, SETTINGS_TYPE)
        if body is None:
            return None
        etag = str(body.pop("_etag", ""))
        return body, etag

    async def put_settings(self, ctx: TenantContext, doc: Doc, if_match: str | None) -> str:
        from azure.core import MatchConditions
        from azure.cosmos.exceptions import (
            CosmosAccessConditionFailedError,
            CosmosResourceExistsError,
            CosmosResourceNotFoundError,
        )

        body = own(ctx, {**doc, "type": SETTINGS_TYPE, "id": SETTINGS_ID})
        body.pop("_etag", None)
        try:
            if if_match:
                saved = await self._tenants.replace_item(
                    SETTINGS_ID, body, etag=if_match, match_condition=MatchConditions.IfNotModified
                )
            else:
                saved = await self._tenants.create_item(body)
        except CosmosResourceExistsError as exc:
            raise PreconditionFailed(SETTINGS_ID) from exc
        except (CosmosAccessConditionFailedError, CosmosResourceNotFoundError) as exc:
            raise PreconditionFailed(SETTINGS_ID) from exc
        return str(saved.get("_etag", ""))

    async def list_custom(self, ctx: TenantContext) -> list[Doc]:
        items = self._tenants.query_items(
            "SELECT * FROM c WHERE c.tenantId = @t AND c.type = @k",
            parameters=[
                {"name": "@t", "value": ctx.tenant_id},
                {"name": "@k", "value": CUSTOM_TYPE},
            ],
            partition_key=ctx.tenant_id,
        )
        out = []
        async for doc in items:
            body = clean(doc)
            body.pop("_etag", None)
            out.append(body)
        out.sort(key=lambda d: (d.get("date", ""), d["id"]))
        return out

    async def get_custom(self, ctx: TenantContext, custom_id: str) -> Doc | None:
        body = await self._read_tenant_doc(ctx, custom_id, CUSTOM_TYPE)
        if body is not None:
            body.pop("_etag", None)
        return body

    async def put_custom(self, ctx: TenantContext, doc: Doc) -> None:
        await self._tenants.upsert_item(own(ctx, {**doc, "type": CUSTOM_TYPE}))

    async def delete_custom(self, ctx: TenantContext, custom_id: str) -> None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            await self._tenants.delete_item(custom_id, partition_key=ctx.tenant_id)
        except CosmosResourceNotFoundError:
            return

    # System scans ------------------------------------------------------------------------------

    async def system_due_plans(self, now_iso: str) -> list[tuple[str, str]]:
        items = self._runs.query_items(
            "SELECT TOP 200 c.tenantId, c.id, c.nextDueAt FROM c WHERE c.type = @k"
            " AND c.state = 'active'"
            " AND IS_STRING(c.nextDueAt) AND c.nextDueAt <= @now",
            parameters=[{"name": "@k", "value": PLAN_TYPE}, {"name": "@now", "value": now_iso}],
        )
        rows = [doc async for doc in items]
        rows.sort(key=lambda d: (d.get("nextDueAt") or "", d["id"]))
        return [(d["tenantId"], d["id"]) for d in rows]

    async def system_active_plans(self) -> list[tuple[str, str]]:
        items = self._runs.query_items(
            "SELECT TOP 1000 c.tenantId, c.id FROM c WHERE c.type = @k AND c.state = 'active'",
            parameters=[{"name": "@k", "value": PLAN_TYPE}],
        )
        return [(d["tenantId"], d["id"]) async for d in items]

    async def system_reminder_tenants(self) -> list[str]:
        # Moment reminders are on by default (FR-040): every active seller tenant.
        items = self._tenants.query_items(
            "SELECT TOP 5000 VALUE c.tenantId FROM c WHERE c.type = 'tenant'"
            " AND c.status = 'active' AND (NOT IS_DEFINED(c.demo) OR c.demo = false)",
        )
        tenants = {t async for t in items}
        tenants |= {t for t, _ in await self.system_active_plans()}
        return sorted(tenants)
