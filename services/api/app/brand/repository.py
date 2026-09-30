"""Cosmos `brands` repository (HPK `/tenantId,/id`; research R9, R10).

Every method takes the `TenantContext`: point operations use `[ctx.tenant_id, id]`, queries pass
the partition prefix `[ctx.tenant_id]`. There is no cross-partition query on a user path; the
reconciler lists tenants through `system_tenants_with_brands`, which returns tenant ids only.
Versions are create-only (409 -> `Conflict`); drafts, brands and regulated profiles use ETags.
"""

from __future__ import annotations

import base64
import hashlib
from typing import TYPE_CHECKING, Any, Protocol

from app.brand.models import Brand, BrandKitDraft, BrandKitVersion, BrandRegulated
from app.db.cosmos import clean, hpk
from app.db.errors import Conflict, PreconditionFailed

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

    from app.tenancy.context import TenantContext


def brand_id_for(tenant_id: str) -> str:
    """One brand per tenant: a stable id derived from the tenant so concurrent first reads cannot
    create two brands (the second create conflicts and re-reads)."""
    digest = hashlib.sha256(f"brand|{tenant_id}".encode()).digest()
    return "b-" + base64.b32encode(digest).decode().rstrip("=")[:26]


def regulated_id(brand_id: str) -> str:
    return f"reg-{brand_id}"


class BrandRepository(Protocol):
    async def get_brand(self, ctx: TenantContext) -> tuple[Brand, str] | None: ...

    async def create_brand(self, ctx: TenantContext, brand: Brand) -> str: ...

    async def replace_brand(self, ctx: TenantContext, brand: Brand, etag: str | None) -> str: ...

    async def get_draft(
        self, ctx: TenantContext, draft_id: str
    ) -> tuple[BrandKitDraft, str] | None: ...

    async def create_draft(self, ctx: TenantContext, draft: BrandKitDraft) -> str: ...

    async def replace_draft(
        self, ctx: TenantContext, draft: BrandKitDraft, etag: str | None
    ) -> str: ...

    async def delete_draft(self, ctx: TenantContext, draft_id: str) -> None: ...

    async def list_drafts(self, ctx: TenantContext) -> list[BrandKitDraft]: ...

    async def get_version(
        self, ctx: TenantContext, brand_id: str, version: int
    ) -> BrandKitVersion | None: ...

    async def create_version(self, ctx: TenantContext, version: BrandKitVersion) -> None: ...

    async def list_versions(self, ctx: TenantContext, brand_id: str) -> list[BrandKitVersion]: ...

    async def get_regulated(
        self, ctx: TenantContext, brand_id: str
    ) -> tuple[BrandRegulated, str] | None: ...

    async def put_regulated(
        self, ctx: TenantContext, doc: BrandRegulated, etag: str | None
    ) -> str: ...

    async def system_tenants_with_brands(self) -> list[str]: ...


class CosmosBrandRepository:
    def __init__(self, container: ContainerProxy) -> None:
        self._c = container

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
        body = clean(doc)
        etag = str(body.pop("_etag", ""))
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
        try:
            if etag:
                saved = await self._c.replace_item(
                    doc["id"], doc, etag=etag, match_condition=MatchConditions.IfNotModified
                )
            else:
                saved = await self._c.upsert_item(doc)
        except (CosmosAccessConditionFailedError, CosmosResourceNotFoundError) as exc:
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
        out = []
        async for doc in items:
            body = clean(doc)
            body.pop("_etag", None)
            out.append(body)
        return out

    # Brand -------------------------------------------------------------------------------------

    async def get_brand(self, ctx: TenantContext) -> tuple[Brand, str] | None:
        got = await self._read(ctx, brand_id_for(ctx.tenant_id))
        if got is None or got[0].get("type") != "brand":
            return None
        return Brand.model_validate(got[0]), got[1]

    async def create_brand(self, ctx: TenantContext, brand: Brand) -> str:
        return await self._create(ctx, brand.to_doc())

    async def replace_brand(self, ctx: TenantContext, brand: Brand, etag: str | None) -> str:
        return await self._replace(ctx, brand.to_doc(), etag)

    # Drafts ------------------------------------------------------------------------------------

    async def get_draft(
        self, ctx: TenantContext, draft_id: str
    ) -> tuple[BrandKitDraft, str] | None:
        got = await self._read(ctx, draft_id)
        if got is None or got[0].get("type") != "brand_kit_draft":
            return None
        return BrandKitDraft.model_validate(got[0]), got[1]

    async def create_draft(self, ctx: TenantContext, draft: BrandKitDraft) -> str:
        return await self._create(ctx, draft.to_doc())

    async def replace_draft(
        self, ctx: TenantContext, draft: BrandKitDraft, etag: str | None
    ) -> str:
        return await self._replace(ctx, draft.to_doc(), etag)

    async def delete_draft(self, ctx: TenantContext, draft_id: str) -> None:
        await self._delete(ctx, draft_id)

    async def list_drafts(self, ctx: TenantContext) -> list[BrandKitDraft]:
        rows = await self._query(
            ctx, "SELECT * FROM c WHERE c.tenantId = @t AND c.type = 'brand_kit_draft'", []
        )
        return [BrandKitDraft.model_validate(r) for r in rows]

    # Versions ----------------------------------------------------------------------------------

    async def get_version(
        self, ctx: TenantContext, brand_id: str, version: int
    ) -> BrandKitVersion | None:
        got = await self._read(ctx, BrandKitVersion.doc_id(brand_id, version))
        if got is None or got[0].get("type") != "brand_kit_version":
            return None
        return BrandKitVersion.model_validate(got[0])

    async def create_version(self, ctx: TenantContext, version: BrandKitVersion) -> None:
        await self._create(ctx, version.to_doc())

    async def list_versions(self, ctx: TenantContext, brand_id: str) -> list[BrandKitVersion]:
        rows = await self._query(
            ctx,
            "SELECT * FROM c WHERE c.tenantId = @t AND c.type = 'brand_kit_version' "
            "AND c.brandId = @b",
            [{"name": "@b", "value": brand_id}],
        )
        versions = [BrandKitVersion.model_validate(r) for r in rows]
        return sorted(versions, key=lambda v: -v.version)

    # Regulated ---------------------------------------------------------------------------------

    async def get_regulated(
        self, ctx: TenantContext, brand_id: str
    ) -> tuple[BrandRegulated, str] | None:
        got = await self._read(ctx, regulated_id(brand_id))
        if got is None or got[0].get("type") != "brand_regulated":
            return None
        return BrandRegulated.model_validate(got[0]), got[1]

    async def put_regulated(self, ctx: TenantContext, doc: BrandRegulated, etag: str | None) -> str:
        if etag:
            return await self._replace(ctx, doc.to_doc(), etag)
        return await self._create(ctx, doc.to_doc())

    async def system_tenants_with_brands(self) -> list[str]:
        items = self._c.query_items(
            "SELECT DISTINCT VALUE c.tenantId FROM c WHERE c.type = 'brand'"
        )
        return sorted({t async for t in items})
