"""Cosmos `assets` repository for the library slice (HPK `/tenantId,/id`).

Point operations use the full key `[ctx.tenant_id, id]`; queries always pass the partition prefix
`[ctx.tenant_id]`, so every read is partition-scoped. The only cross-partition query is
`system_tenants_with_library` (reconciler), which returns tenant ids only. ETags are returned next
to the model, never inside it; a stale ETag raises `PreconditionFailed`.
"""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING, Any

from app.db.cosmos import clean, hpk
from app.db.errors import Conflict, PreconditionFailed
from app.library.models import LibraryAsset, LibraryBatch, SkuClusterDoc
from app.library.ports import AssetFilter

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

    from app.tenancy.context import TenantContext

ASSET = "library_asset"
CLUSTER = "sku_cluster"
BATCH = "library_batch"

# Records of batches that were never committed are not part of the library yet.
_LISTED = (
    "c.type = 'library_asset' AND c.status != 'deleted' "
    "AND NOT (c.status = 'uploaded' AND ARRAY_LENGTH(c.lineage.runIds) = 0)"
)


def _split(doc: dict[str, Any]) -> tuple[dict[str, Any], str]:
    body = clean(doc)
    etag = str(body.pop("_etag", ""))
    return body, etag


def filter_clause(flt: AssetFilter) -> tuple[str, list[dict[str, Any]]]:
    """SQL predicate and parameters for the list filters (values always parameterized)."""
    parts = [_LISTED]
    params: list[dict[str, Any]] = []
    if not flt.include_duplicates and flt.status != "duplicate":
        parts.append("c.duplicate.isPrimary = true")
    if flt.categories:
        parts.append("ARRAY_CONTAINS(@cats, c.category)")
        params.append({"name": "@cats", "value": list(flt.categories)})
    if flt.sku_cluster_id:
        parts.append("c.skuClusterId = @sku")
        params.append({"name": "@sku", "value": flt.sku_cluster_id})
    if flt.quality_band:
        parts.append("c.quality.band = @qb")
        params.append({"name": "@qb", "value": flt.quality_band})
    if flt.cutout_status:
        parts.append("c.cutout.status = @cs")
        params.append({"name": "@cs", "value": flt.cutout_status})
    if flt.people is True:
        parts.append("c.people.count > 0")
    elif flt.people is False:
        parts.append("c.people.count = 0")
    if flt.consent:
        parts.append("c.people.consent = @consent")
        params.append({"name": "@consent", "value": flt.consent})
    if flt.status:
        parts.append("c.status = @status")
        params.append({"name": "@status", "value": flt.status})
    return " AND ".join(parts), params


class CosmosLibraryRepository:
    def __init__(self, container: ContainerProxy) -> None:
        self._c = container

    # Helpers -----------------------------------------------------------------------------

    @staticmethod
    def _own(ctx: TenantContext, doc: dict[str, Any]) -> None:
        if doc.get("tenantId") != ctx.tenant_id:
            raise ValueError("document tenant does not match context")

    async def _create(self, ctx: TenantContext, doc: dict[str, Any]) -> str:
        from azure.cosmos.exceptions import CosmosResourceExistsError

        self._own(ctx, doc)
        try:
            created = await self._c.create_item(doc)
        except CosmosResourceExistsError as exc:
            raise Conflict(doc["id"]) from exc
        return str(created.get("_etag", ""))

    async def _read(self, ctx: TenantContext, item_id: str) -> tuple[dict[str, Any], str] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            doc = await self._c.read_item(item_id, partition_key=hpk(ctx.tenant_id, item_id))
        except CosmosResourceNotFoundError:
            return None
        body, etag = _split(doc)
        if body.get("tenantId") != ctx.tenant_id:
            return None
        return body, etag

    async def _replace(self, ctx: TenantContext, doc: dict[str, Any], etag: str | None) -> str:
        from azure.core import MatchConditions
        from azure.cosmos.exceptions import (
            CosmosAccessConditionFailedError,
            CosmosResourceNotFoundError,
        )

        self._own(ctx, doc)
        kwargs: dict[str, Any] = {}
        if etag:
            kwargs = {"etag": etag, "match_condition": MatchConditions.IfNotModified}
        try:
            if etag:
                saved = await self._c.replace_item(doc["id"], doc, **kwargs)
            else:
                saved = await self._c.upsert_item(doc)
        except CosmosAccessConditionFailedError as exc:
            raise PreconditionFailed(doc["id"]) from exc
        except CosmosResourceNotFoundError as exc:
            raise PreconditionFailed(doc["id"]) from exc
        return str(saved.get("_etag", ""))

    async def _delete(self, ctx: TenantContext, item_id: str) -> None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            await self._c.delete_item(item_id, partition_key=hpk(ctx.tenant_id, item_id))
        except CosmosResourceNotFoundError:
            return

    async def _query(
        self, ctx: TenantContext, sql: str, params: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        items = self._c.query_items(
            sql,
            parameters=[{"name": "@t", "value": ctx.tenant_id}, *params],
            partition_key=[ctx.tenant_id],
        )
        return [doc async for doc in items]

    async def _assets(
        self, ctx: TenantContext, where: str, params: list[dict[str, Any]] | None = None
    ) -> list[LibraryAsset]:
        docs = await self._query(
            ctx, f"SELECT * FROM c WHERE c.tenantId = @t AND {where}", params or []
        )
        return [LibraryAsset.model_validate(_split(d)[0]) for d in docs]

    async def _scalar(
        self, ctx: TenantContext, sql: str, params: list[dict[str, Any]] | None = None
    ) -> int:
        values = await self._query(ctx, sql, params or [])
        return int(values[0]) if values and values[0] is not None else 0

    # Assets ------------------------------------------------------------------------------

    async def create_asset(self, ctx: TenantContext, asset: LibraryAsset) -> str:
        return await self._create(ctx, asset.to_doc())

    async def get_asset(self, ctx: TenantContext, asset_id: str) -> tuple[LibraryAsset, str] | None:
        found = await self._read(ctx, asset_id)
        if found is None or found[0].get("type") != ASSET:
            return None
        return LibraryAsset.model_validate(found[0]), found[1]

    async def replace_asset(
        self, ctx: TenantContext, asset: LibraryAsset, etag: str | None = None
    ) -> str:
        return await self._replace(ctx, asset.to_doc(), etag)

    async def remove_asset(self, ctx: TenantContext, asset_id: str) -> None:
        await self._delete(ctx, asset_id)

    async def list_assets(
        self, ctx: TenantContext, flt: AssetFilter, cursor: str | None, limit: int
    ) -> tuple[list[tuple[LibraryAsset, str]], str | None]:
        where, params = filter_clause(flt)
        pager = self._c.query_items(
            f"SELECT * FROM c WHERE c.tenantId = @t AND {where} ORDER BY c.createdAt DESC",
            parameters=[{"name": "@t", "value": ctx.tenant_id}, *params],
            partition_key=[ctx.tenant_id],
            max_item_count=limit,
        ).by_page(cursor)
        items: list[tuple[LibraryAsset, str]] = []
        async for page in pager:
            async for doc in page:
                body, etag = _split(doc)
                items.append((LibraryAsset.model_validate(body), etag))
            break
        next_cursor = pager.continuation_token if len(items) >= limit else None
        return items, next_cursor or None

    async def group_counts(
        self, ctx: TenantContext, flt: AssetFilter, field: str
    ) -> dict[str, int]:
        if field not in ("category", "skuClusterId"):
            raise ValueError(f"unsupported group field {field}")
        where, params = filter_clause(flt)
        docs = await self._query(
            ctx,
            f"SELECT c.{field} AS k, COUNT(1) AS n FROM c WHERE c.tenantId = @t AND {where} "
            f"GROUP BY c.{field}",
            params,
        )
        return {str(d["k"]): int(d["n"]) for d in docs if d.get("k")}

    async def get_assets(
        self, ctx: TenantContext, asset_ids: list[str]
    ) -> list[tuple[LibraryAsset, str]]:
        found = await asyncio.gather(*(self.get_asset(ctx, i) for i in dict.fromkeys(asset_ids)))
        return [item for item in found if item is not None]

    async def find_by_sha256(self, ctx: TenantContext, sha256: str) -> LibraryAsset | None:
        found = await self._assets(
            ctx,
            "c.type = 'library_asset' AND c.status != 'deleted' "
            "AND c.fingerprint.sha256 = @h "
            "AND IS_DEFINED(c.files.original) AND NOT IS_NULL(c.files.original)",
            [{"name": "@h", "value": sha256}],
        )
        found.sort(key=lambda a: a.createdAt)
        return found[0] if found else None

    async def count_active(self, ctx: TenantContext) -> int:
        return await self._scalar(
            ctx, f"SELECT VALUE COUNT(1) FROM c WHERE c.tenantId = @t AND {_LISTED}"
        )

    async def count_created_since(self, ctx: TenantContext, since_iso: str) -> int:
        return await self._scalar(
            ctx,
            "SELECT VALUE COUNT(1) FROM c WHERE c.tenantId = @t AND c.type = 'library_asset' "
            "AND c.createdAt >= @since "
            "AND NOT (c.status = 'uploaded' AND ARRAY_LENGTH(c.lineage.runIds) = 0)",
            [{"name": "@since", "value": since_iso}],
        )

    async def list_cluster_members(self, ctx: TenantContext, sku_id: str) -> list[LibraryAsset]:
        return await self._assets(
            ctx,
            "c.type = 'library_asset' AND c.status != 'deleted' AND c.skuClusterId = @s",
            [{"name": "@s", "value": sku_id}],
        )

    async def list_duplicate_group(self, ctx: TenantContext, group_id: str) -> list[LibraryAsset]:
        return await self._assets(
            ctx,
            "c.type = 'library_asset' AND c.status != 'deleted' AND c.duplicate.groupId = @g",
            [{"name": "@g", "value": group_id}],
        )

    async def list_for_reconcile(self, ctx: TenantContext) -> list[LibraryAsset]:
        return await self._assets(
            ctx,
            "c.type = 'library_asset' AND (c.indexState = 'stale' OR c.purgeState = 'pending' "
            "OR c.embeddings.image = 'pending' OR c.status = 'quarantined' "
            "OR c.status = 'processing' "
            "OR (c.status = 'uploaded' AND ARRAY_LENGTH(c.lineage.runIds) > 0))",
        )

    # Clusters ----------------------------------------------------------------------------

    async def create_cluster(self, ctx: TenantContext, cluster: SkuClusterDoc) -> str:
        return await self._create(ctx, cluster.to_doc())

    async def get_cluster(
        self, ctx: TenantContext, sku_id: str
    ) -> tuple[SkuClusterDoc, str] | None:
        found = await self._read(ctx, sku_id)
        if found is None or found[0].get("type") != CLUSTER:
            return None
        return SkuClusterDoc.model_validate(found[0]), found[1]

    async def replace_cluster(
        self, ctx: TenantContext, cluster: SkuClusterDoc, etag: str | None = None
    ) -> str:
        return await self._replace(ctx, cluster.to_doc(), etag)

    async def delete_cluster(self, ctx: TenantContext, sku_id: str) -> None:
        await self._delete(ctx, sku_id)

    async def list_clusters(self, ctx: TenantContext) -> list[tuple[SkuClusterDoc, str]]:
        docs = await self._query(
            ctx, "SELECT * FROM c WHERE c.tenantId = @t AND c.type = 'sku_cluster'", []
        )
        out = []
        for doc in docs:
            body, etag = _split(doc)
            out.append((SkuClusterDoc.model_validate(body), etag))
        out.sort(key=lambda item: item[0].name.lower())
        return out

    # Batches -----------------------------------------------------------------------------

    async def create_batch(self, ctx: TenantContext, batch: LibraryBatch) -> str:
        return await self._create(ctx, batch.to_doc())

    async def get_batch(self, ctx: TenantContext, batch_id: str) -> tuple[LibraryBatch, str] | None:
        found = await self._read(ctx, batch_id)
        if found is None or found[0].get("type") != BATCH:
            return None
        return LibraryBatch.model_validate(found[0]), found[1]

    async def replace_batch(
        self, ctx: TenantContext, batch: LibraryBatch, etag: str | None = None
    ) -> str:
        return await self._replace(ctx, batch.to_doc(), etag)

    async def list_batches(self, ctx: TenantContext) -> list[LibraryBatch]:
        docs = await self._query(
            ctx, "SELECT * FROM c WHERE c.tenantId = @t AND c.type = 'library_batch'", []
        )
        return [LibraryBatch.model_validate(_split(d)[0]) for d in docs]

    async def delete_batch(self, ctx: TenantContext, batch_id: str) -> None:
        await self._delete(ctx, batch_id)

    # Reconciler --------------------------------------------------------------------------

    async def system_tenants_with_library(self) -> list[str]:
        items = self._c.query_items(
            "SELECT DISTINCT VALUE c.tenantId FROM c "
            "WHERE c.type IN ('library_asset', 'sku_cluster', 'library_batch')"
        )
        return sorted({str(value) async for value in items if value})
