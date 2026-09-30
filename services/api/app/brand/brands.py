"""Brand document helpers shared by the service, the kit run and the reconciler."""

from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING

from app.brand.models import Brand
from app.brand.repository import brand_id_for
from app.core.errors import JrError
from app.core.ids import iso
from app.db.errors import Conflict, PreconditionFailed

if TYPE_CHECKING:
    from app.brand.ports import BrandDeps
    from app.tenancy.context import TenantContext

RETRIES = 4


async def get_or_create(deps: BrandDeps, ctx: TenantContext) -> tuple[Brand, str]:
    found = await deps.repo.get_brand(ctx)
    if found is not None:
        return found
    now = iso()
    brand = Brand(
        id=brand_id_for(ctx.tenant_id),
        tenantId=ctx.tenant_id,
        name=(ctx.tenant.display_name or "Toko")[:80],
        createdAt=now,
        updatedAt=now,
    )
    try:
        etag = await deps.repo.create_brand(ctx, brand)
        return brand, etag
    except Conflict:
        found = await deps.repo.get_brand(ctx)
        if found is None:
            raise
        return found


async def update(
    deps: BrandDeps, ctx: TenantContext, change: Callable[[Brand], None]
) -> tuple[Brand, str]:
    """Read-modify-write with If-Match; retried on concurrent writes. `change` may raise."""
    for _ in range(RETRIES):
        brand, etag = await get_or_create(deps, ctx)
        change(brand)
        brand.updatedAt = iso()
        try:
            new_etag = await deps.repo.replace_brand(ctx, brand, etag)
            return brand, new_etag
        except PreconditionFailed:
            continue
    raise JrError("BRANDKIT_CONFLICT")
