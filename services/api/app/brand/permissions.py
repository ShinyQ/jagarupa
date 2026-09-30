"""Brand permissions (research R15): `brand.read` and `brand.write`, granted to `owner` (the only
tenant role) in the 001 permission map `app.tenancy.models.ROLE_PERMISSIONS`."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

BRAND_READ = "brand.read"
BRAND_WRITE = "brand.write"


def require_read(ctx: TenantContext) -> None:
    ctx.require(BRAND_READ)  # type: ignore[arg-type]


def require_write(ctx: TenantContext) -> None:
    ctx.require(BRAND_WRITE)  # type: ignore[arg-type]
