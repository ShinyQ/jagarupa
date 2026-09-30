"""Tenancy repositories (research R5, FR-019, FR-021).

Rules enforced here and by `tests/tenancy/test_repository_guard.py`:
- every tenant-owned operation takes a `TenantContext` as its first argument and uses
  `ctx.tenant_id` as the partition key;
- methods prefixed `system_` are the only exceptions (context loading from verified headers,
  provisioning, restart recovery) and still read inside a single partition unless documented.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol

from app.core.ids import iso
from app.db.cosmos import clean
from app.db.errors import Conflict, PreconditionFailed
from app.tenancy.models import Membership, Tenant, TenantSettings, User

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

    from app.tenancy.context import TenantContext


class TenantRepository(Protocol):
    async def system_get_tenant(self, tenant_id: str) -> Tenant | None: ...

    async def system_get_membership(self, tenant_id: str, user_id: str) -> Membership | None: ...

    async def system_create_tenant(self, tenant: Tenant, membership: Membership) -> bool:
        """Create tenant and owner membership; False when the tenant already exists."""

    async def system_upsert_membership(self, membership: Membership) -> None: ...

    async def get(self, ctx: TenantContext) -> Tenant: ...

    async def update_settings(self, ctx: TenantContext, settings: TenantSettings) -> Tenant: ...


class UserRepository(Protocol):
    async def system_get(self, user_id: str) -> tuple[User, str] | None:
        """Return (user, etag)."""

    async def system_create(self, user: User) -> str:
        """Create; raise Conflict if it exists. Returns etag."""

    async def system_replace(self, user: User, etag: str) -> str:
        """Replace with If-Match; raise PreconditionFailed on mismatch."""


class CosmosTenantRepository:
    def __init__(self, container: ContainerProxy) -> None:
        self._c = container

    async def _read(self, tenant_id: str, item_id: str) -> dict[str, Any] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            return clean(await self._c.read_item(item_id, partition_key=tenant_id))
        except CosmosResourceNotFoundError:
            return None

    async def system_get_tenant(self, tenant_id: str) -> Tenant | None:
        doc = await self._read(tenant_id, tenant_id)
        return Tenant.model_validate(doc) if doc else None

    async def system_get_membership(self, tenant_id: str, user_id: str) -> Membership | None:
        doc = await self._read(tenant_id, f"m-{user_id}")
        return Membership.model_validate(doc) if doc else None

    async def system_create_tenant(self, tenant: Tenant, membership: Membership) -> bool:
        from azure.cosmos.exceptions import CosmosResourceExistsError

        if await self._read(tenant.tenant_id, tenant.tenant_id) is not None:
            return False
        # Membership first: a crash between the writes leaves no tenant, so a retry creates
        # it (a tenant without its owner membership would lock the seller out).
        await self._c.upsert_item(membership.to_doc())
        try:
            await self._c.create_item(tenant.to_doc())
        except CosmosResourceExistsError:
            return False
        return True

    async def system_upsert_membership(self, membership: Membership) -> None:
        await self._c.upsert_item(membership.to_doc())

    async def get(self, ctx: TenantContext) -> Tenant:
        tenant = await self.system_get_tenant(ctx.tenant_id)
        if tenant is None:
            from app.core.errors import JrError

            raise JrError("TENANT_FORBIDDEN")
        return tenant

    async def update_settings(self, ctx: TenantContext, settings: TenantSettings) -> Tenant:
        tenant = await self.get(ctx)
        tenant.settings = settings
        tenant.updated_at = iso()
        await self._c.replace_item(ctx.tenant_id, tenant.to_doc())
        return tenant


class CosmosUserRepository:
    def __init__(self, container: ContainerProxy) -> None:
        self._c = container

    async def system_get(self, user_id: str) -> tuple[User, str] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            doc = await self._c.read_item(user_id, partition_key=user_id)
        except CosmosResourceNotFoundError:
            return None
        return User.model_validate(clean(doc)), doc.get("_etag", "")

    async def system_create(self, user: User) -> str:
        from azure.cosmos.exceptions import CosmosResourceExistsError

        try:
            doc = await self._c.create_item(user.to_doc())
        except CosmosResourceExistsError as exc:
            raise Conflict(user.user_id) from exc
        return doc.get("_etag", "")

    async def system_replace(self, user: User, etag: str) -> str:
        from azure.core import MatchConditions
        from azure.cosmos.exceptions import CosmosAccessConditionFailedError

        try:
            doc = await self._c.replace_item(
                user.user_id,
                user.to_doc(),
                etag=etag,
                match_condition=MatchConditions.IfNotModified,
            )
        except CosmosAccessConditionFailedError as exc:
            raise PreconditionFailed(user.user_id) from exc
        return doc.get("_etag", "")
