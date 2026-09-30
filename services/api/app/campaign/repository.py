"""Campaign documents (T015, data-model sections 2 to 7).

Candidate, copy, result, brand snapshot and replay documents live in `jr/runs` next to the run
document; the per-brand `preset_preference` lives in `jr/brands`. Both containers use HPK
`/tenantId,/id`: every read and write is keyed by the tenant of the context and re-checked on read,
so another tenant's document is simply not found.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

from app.db.cosmos import clean, hpk
from app.db.errors import Conflict, PreconditionFailed

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

    from app.tenancy.context import TenantContext

DOC_TYPES: frozenset[str] = frozenset(
    {
        "campaign_candidate",
        "campaign_copy",
        "campaign_result",
        "campaign_brand_snapshot",
        "campaign_replay",
        # 009 composer
        "composed_asset",
        "listing_pack_export",
        # 008: resolved rule set pinned on the run (data-model section 3).
        "run_rules_snapshot",
        # 010 approval reads 007 final verdicts.
        "guardian_verdict",
        # 008: owner confirmation of a MAJOR finding (data-model section 6).
        "rule_confirmation",
    }
)
PREFERENCE_TYPE = "preset_preference"


def preference_id(brand_id: str) -> str:
    return f"pp-{brand_id}"


def _check_type(doc_type: str) -> None:
    if doc_type not in DOC_TYPES:
        raise ValueError(f"unknown campaign document type {doc_type!r}")


def own(ctx: TenantContext, doc: dict[str, Any]) -> dict[str, Any]:
    """Stamp the context tenant; a document of another tenant is a programming error."""
    tenant = doc.get("tenantId")
    if tenant is not None and tenant != ctx.tenant_id:
        raise ValueError("document tenant does not match context")
    return {**doc, "tenantId": ctx.tenant_id}


class CampaignRepository(Protocol):
    async def put_doc(self, ctx: TenantContext, doc: dict[str, Any]) -> None:
        """Upsert a campaign document (`type` in DOC_TYPES, `id` set)."""

    async def get_doc(
        self, ctx: TenantContext, doc_id: str, doc_type: str
    ) -> dict[str, Any] | None: ...

    async def list_run_docs(
        self, ctx: TenantContext, run_id: str, doc_type: str
    ) -> list[dict[str, Any]]: ...

    async def delete_doc(self, ctx: TenantContext, doc_id: str) -> None: ...

    async def count_type(self, ctx: TenantContext, doc_type: str) -> int: ...

    async def list_type(self, ctx: TenantContext, doc_type: str) -> list[dict[str, Any]]: ...

    async def get_preference(
        self, ctx: TenantContext, brand_id: str
    ) -> tuple[dict[str, Any] | None, str | None]: ...

    async def put_preference(
        self, ctx: TenantContext, doc: dict[str, Any], if_match: str | None
    ) -> str:
        """Create (if_match None) or replace with optimistic concurrency; raises Conflict when a
        create races, PreconditionFailed when the etag changed. Returns the new etag."""


class CosmosCampaignRepository:
    def __init__(self, runs: ContainerProxy, brands: ContainerProxy) -> None:
        self._runs = runs
        self._brands = brands

    async def put_doc(self, ctx: TenantContext, doc: dict[str, Any]) -> None:
        _check_type(doc.get("type", ""))
        await self._runs.upsert_item(own(ctx, doc))

    async def get_doc(
        self, ctx: TenantContext, doc_id: str, doc_type: str
    ) -> dict[str, Any] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        _check_type(doc_type)
        try:
            doc = await self._runs.read_item(doc_id, partition_key=hpk(ctx.tenant_id, doc_id))
        except CosmosResourceNotFoundError:
            return None
        body = clean(doc)
        body.pop("_etag", None)
        if body.get("tenantId") != ctx.tenant_id or body.get("type") != doc_type:
            return None
        return body

    async def _query(
        self, ctx: TenantContext, sql: str, params: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        items = self._runs.query_items(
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

    async def list_run_docs(
        self, ctx: TenantContext, run_id: str, doc_type: str
    ) -> list[dict[str, Any]]:
        _check_type(doc_type)
        return await self._query(
            ctx,
            "SELECT * FROM c WHERE c.tenantId = @t AND c.type = @k AND c.runId = @r",
            [{"name": "@k", "value": doc_type}, {"name": "@r", "value": run_id}],
        )

    async def list_type(self, ctx: TenantContext, doc_type: str) -> list[dict[str, Any]]:
        _check_type(doc_type)
        return await self._query(
            ctx,
            "SELECT * FROM c WHERE c.tenantId = @t AND c.type = @k",
            [{"name": "@k", "value": doc_type}],
        )

    async def delete_doc(self, ctx: TenantContext, doc_id: str) -> None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            await self._runs.delete_item(doc_id, partition_key=hpk(ctx.tenant_id, doc_id))
        except CosmosResourceNotFoundError:
            return

    async def count_type(self, ctx: TenantContext, doc_type: str) -> int:
        _check_type(doc_type)
        items = self._runs.query_items(
            "SELECT VALUE COUNT(1) FROM c WHERE c.tenantId = @t AND c.type = @k",
            parameters=[
                {"name": "@t", "value": ctx.tenant_id},
                {"name": "@k", "value": doc_type},
            ],
            partition_key=[ctx.tenant_id],
        )
        values = [value async for value in items]
        return int(values[0]) if values else 0

    async def get_preference(
        self, ctx: TenantContext, brand_id: str
    ) -> tuple[dict[str, Any] | None, str | None]:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        item_id = preference_id(brand_id)
        try:
            doc = await self._brands.read_item(item_id, partition_key=hpk(ctx.tenant_id, item_id))
        except CosmosResourceNotFoundError:
            return None, None
        body = clean(doc)
        etag = str(body.pop("_etag", "")) or None
        if body.get("tenantId") != ctx.tenant_id or body.get("type") != PREFERENCE_TYPE:
            return None, None
        return body, etag

    async def put_preference(
        self, ctx: TenantContext, doc: dict[str, Any], if_match: str | None
    ) -> str:
        from azure.core import MatchConditions
        from azure.cosmos.exceptions import (
            CosmosAccessConditionFailedError,
            CosmosResourceExistsError,
            CosmosResourceNotFoundError,
        )

        body = own(ctx, {**doc, "type": PREFERENCE_TYPE, "id": preference_id(doc["brandId"])})
        try:
            if if_match:
                saved = await self._brands.replace_item(
                    body["id"], body, etag=if_match, match_condition=MatchConditions.IfNotModified
                )
            else:
                saved = await self._brands.create_item(body)
        except CosmosResourceExistsError as exc:
            raise Conflict(body["id"]) from exc
        except (CosmosAccessConditionFailedError, CosmosResourceNotFoundError) as exc:
            raise PreconditionFailed(body["id"]) from exc
        return str(saved.get("_etag", ""))
