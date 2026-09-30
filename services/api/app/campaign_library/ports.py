"""Ports of the campaign library slice (feature 011) and their Cosmos adapters.

Records read or written here (data-model sections 1 to 4):

- `jr/runs`: the run document, 006 `campaign_result` and `campaign_brand_snapshot`, 009
  `composed_asset` and 007 `guardian_verdict` (read only; written by those features).
- `jr/assets`: `final_asset` (owned by 011) and 003 `library_asset` records with
  `kind: approved_campaign` (written by 010 through `CampaignLibraryService.add_approved`).

Every call is keyed by the context tenant (HPK `/tenantId,/id`) and re-checked on read, so a
record of another tenant is indistinguishable from a missing one.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

from app.db.cosmos import clean, hpk
from app.db.errors import Conflict, PreconditionFailed

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

    from app.tenancy.context import TenantContext

RUN_DOC_TYPES = frozenset(
    {"run", "campaign_result", "campaign_brand_snapshot", "composed_asset", "guardian_verdict"}
)
APPROVED_KIND = "approved_campaign"


class CampaignLibraryRepository(Protocol):
    async def get_run_doc(
        self, ctx: TenantContext, doc_id: str, doc_type: str
    ) -> dict[str, Any] | None: ...

    async def list_run_docs(
        self, ctx: TenantContext, run_id: str, doc_type: str
    ) -> list[dict[str, Any]]: ...

    async def get_final_asset(
        self, ctx: TenantContext, final_id: str
    ) -> tuple[dict[str, Any], str] | None: ...

    async def put_final_asset(
        self, ctx: TenantContext, doc: dict[str, Any], etag: str | None
    ) -> str:
        """Create when `etag` is None (Conflict if it exists), else replace with if-match."""

    async def list_final_assets(
        self, ctx: TenantContext, *, run_id: str | None = None
    ) -> list[dict[str, Any]]: ...

    async def list_approved(
        self,
        ctx: TenantContext,
        *,
        campaign_id: str | None = None,
        asset_ids: list[str] | None = None,
        brand_id: str | None = None,
    ) -> list[dict[str, Any]]:
        """Non-deleted `library_asset` records of kind `approved_campaign`."""

    async def put_approved(self, ctx: TenantContext, doc: dict[str, Any]) -> None: ...


def _own(ctx: TenantContext, doc: dict[str, Any]) -> dict[str, Any]:
    if doc.get("tenantId") not in (None, ctx.tenant_id):
        raise ValueError("document tenant does not match context")
    return {**doc, "tenantId": ctx.tenant_id}


class CosmosCampaignLibraryRepository:
    def __init__(self, runs: ContainerProxy, assets: ContainerProxy) -> None:
        self._runs = runs
        self._assets = assets

    async def _read(
        self, container: ContainerProxy, ctx: TenantContext, doc_id: str
    ) -> dict[str, Any] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            doc = await container.read_item(doc_id, partition_key=hpk(ctx.tenant_id, doc_id))
        except CosmosResourceNotFoundError:
            return None
        return doc if doc.get("tenantId") == ctx.tenant_id else None

    async def _query(
        self, container: ContainerProxy, ctx: TenantContext, sql: str, params: list[dict]
    ) -> list[dict[str, Any]]:
        items = container.query_items(
            sql,
            parameters=[{"name": "@t", "value": ctx.tenant_id}, *params],
            partition_key=[ctx.tenant_id],
        )
        out = []
        async for doc in items:
            body = clean(doc)
            body.pop("_etag", None)
            out.append(body)
        return out

    async def get_run_doc(
        self, ctx: TenantContext, doc_id: str, doc_type: str
    ) -> dict[str, Any] | None:
        if doc_type not in RUN_DOC_TYPES:
            raise ValueError(f"unknown run document type {doc_type!r}")
        doc = await self._read(self._runs, ctx, doc_id)
        if doc is None or doc.get("type") != doc_type:
            return None
        body = clean(doc)
        body.pop("_etag", None)
        return body

    async def list_run_docs(
        self, ctx: TenantContext, run_id: str, doc_type: str
    ) -> list[dict[str, Any]]:
        if doc_type not in RUN_DOC_TYPES:
            raise ValueError(f"unknown run document type {doc_type!r}")
        return await self._query(
            self._runs,
            ctx,
            "SELECT * FROM c WHERE c.tenantId = @t AND c.type = @k AND c.runId = @r",
            [{"name": "@k", "value": doc_type}, {"name": "@r", "value": run_id}],
        )

    async def get_final_asset(
        self, ctx: TenantContext, final_id: str
    ) -> tuple[dict[str, Any], str] | None:
        doc = await self._read(self._assets, ctx, final_id)
        if doc is None or doc.get("type") != "final_asset":
            return None
        body = clean(doc)
        etag = body.pop("_etag", "")
        return body, etag

    async def put_final_asset(
        self, ctx: TenantContext, doc: dict[str, Any], etag: str | None
    ) -> str:
        from azure.core import MatchConditions
        from azure.cosmos.exceptions import CosmosHttpResponseError

        body = _own(ctx, {**doc, "type": "final_asset"})
        try:
            if etag is None:
                saved = await self._assets.create_item(body)
            else:
                saved = await self._assets.replace_item(
                    body["id"], body, etag=etag, match_condition=MatchConditions.IfNotModified
                )
        except CosmosHttpResponseError as exc:
            if exc.status_code == 409:
                raise Conflict(body["id"]) from exc
            if exc.status_code == 412:
                raise PreconditionFailed(body["id"]) from exc
            raise
        return saved.get("_etag", "")

    async def list_final_assets(
        self, ctx: TenantContext, *, run_id: str | None = None
    ) -> list[dict[str, Any]]:
        sql = "SELECT * FROM c WHERE c.tenantId = @t AND c.type = 'final_asset'"
        params: list[dict] = []
        if run_id:
            sql += " AND c.runId = @r"
            params.append({"name": "@r", "value": run_id})
        return await self._query(self._assets, ctx, sql, params)

    async def list_approved(
        self,
        ctx: TenantContext,
        *,
        campaign_id: str | None = None,
        asset_ids: list[str] | None = None,
        brand_id: str | None = None,
    ) -> list[dict[str, Any]]:
        sql = (
            "SELECT * FROM c WHERE c.tenantId = @t AND c.type = 'library_asset' "
            "AND c.kind = @kind AND c.status != 'deleted'"
        )
        params: list[dict] = [{"name": "@kind", "value": APPROVED_KIND}]
        if campaign_id:
            sql += " AND c.campaignId = @c"
            params.append({"name": "@c", "value": campaign_id})
        if brand_id:
            sql += " AND c.brandId = @b"
            params.append({"name": "@b", "value": brand_id})
        if asset_ids is not None:
            if not asset_ids:
                return []
            sql += " AND ARRAY_CONTAINS(@ids, c.id)"
            params.append({"name": "@ids", "value": list(asset_ids)})
        return await self._query(self._assets, ctx, sql, params)

    async def put_approved(self, ctx: TenantContext, doc: dict[str, Any]) -> None:
        body = _own(ctx, {**doc, "type": "library_asset", "kind": APPROVED_KIND})
        await self._assets.upsert_item(body)
