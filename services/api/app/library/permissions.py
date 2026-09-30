"""Library permissions (FR-047): `library.read` and `library.write`, granted to `owner` (the only
tenant role) in the 001 permission map `app.tenancy.models.ROLE_PERMISSIONS`."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

LIBRARY_READ = "library.read"
LIBRARY_WRITE = "library.write"


def require_read(ctx: TenantContext) -> None:
    ctx.require(LIBRARY_READ)


def require_write(ctx: TenantContext) -> None:
    ctx.require(LIBRARY_WRITE)


def can_edit(ctx: TenantContext) -> bool:
    """Demo sessions may edit (allowlisted writes); only delete is refused for them."""
    return LIBRARY_WRITE in ctx.permissions
