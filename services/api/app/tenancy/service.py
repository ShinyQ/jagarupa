"""Identity resolution, allowlisted seller provisioning, demo seeding and settings (R4, FR-011a).

Provisioning is idempotent: the user document holds `provisionedTenantId`, written with an ETag
check before the tenant is created, so concurrent first sign-ins create at most one tenant.
"""

from __future__ import annotations

import asyncio
import logging
import random
from dataclasses import dataclass

from app.core.config import DEMO_TENANT_ID, DEMO_USER_ID, Settings
from app.core.errors import JrError
from app.core.ids import iso, ulid, user_id_for
from app.credits.ledger import CreditLedger
from app.credits.pricing import PlatformConfig
from app.db.errors import Conflict, PreconditionFailed
from app.images.catalog import ImageCatalog
from app.tenancy.allowlist import SellerAllowlist
from app.tenancy.audit import AuditWriter
from app.tenancy.context import TenantContext
from app.tenancy.models import Membership, Tenant, TenantSettings, User
from app.tenancy.repository import TenantRepository, UserRepository

logger = logging.getLogger(__name__)

DEMO_EMAIL = "demo@jagarupa.local"
DEMO_DISPLAY_NAME = "Juri Demo"
DEMO_TENANT_NAME = "Bu Sari"
MAX_RETRIES = 10


async def _backoff() -> None:
    await asyncio.sleep(random.uniform(0.001, 0.02))


@dataclass(frozen=True)
class IdentityClaims:
    provider: str
    issuer: str
    subject: str
    email: str
    email_verified: bool
    display_name: str


@dataclass(frozen=True)
class ResolvedIdentity:
    user_id: str
    active_tenant_id: str | None
    provisioned: bool


class TenancyService:
    def __init__(
        self,
        *,
        tenants: TenantRepository,
        users: UserRepository,
        ledger: CreditLedger,
        audit: AuditWriter,
        catalog: ImageCatalog,
        platform: PlatformConfig,
        settings: Settings,
    ) -> None:
        self.tenants = tenants
        self.users = users
        self.ledger = ledger
        self.audit = audit
        self.catalog = catalog
        self.platform = platform
        self.settings = settings

    @property
    def allowlist(self) -> SellerAllowlist:
        return SellerAllowlist.parse(self.settings.seller_allowlist)

    # Identity ------------------------------------------------------------------------------

    async def resolve(self, claims: IdentityClaims) -> ResolvedIdentity:
        if claims.provider == "demo":
            if not self.settings.demo_login_enabled:
                raise JrError("UNAUTHENTICATED", "Demo login is disabled.")
            await self.ensure_demo_tenant()
            user = await self._upsert_user(
                User(
                    user_id=DEMO_USER_ID,
                    provider="demo",
                    issuer="demo",
                    subject="demo",
                    email=DEMO_EMAIL,
                    email_verified=True,
                    display_name=DEMO_DISPLAY_NAME,
                    tenant_id=DEMO_TENANT_ID,
                )
            )
            return ResolvedIdentity(user.user_id, DEMO_TENANT_ID, False)

        if claims.provider != "entra" or not claims.issuer or not claims.subject:
            raise JrError("UNAUTHENTICATED", "Unsupported identity.")
        user = await self._upsert_user(
            User(
                user_id=user_id_for(claims.issuer, claims.subject),
                provider="entra",
                issuer=claims.issuer,
                subject=claims.subject,
                email=claims.email.strip().lower(),
                email_verified=claims.email_verified,
                display_name=claims.display_name[:120],
            )
        )
        if user.tenant_id and await self._active_member(user.tenant_id, user.user_id):
            return ResolvedIdentity(user.user_id, user.tenant_id, False)
        if user.provisioned_tenant_id:
            # Another request won the provisioning race or provisioning was interrupted.
            await self._complete_provisioning(user, user.provisioned_tenant_id)
            active = await self._active_member(user.provisioned_tenant_id, user.user_id)
            return ResolvedIdentity(
                user.user_id, user.provisioned_tenant_id if active else None, False
            )
        if not self.allowlist.allows(user.email, user.email_verified):
            return ResolvedIdentity(user.user_id, None, False)
        tenant_id, won = await self._claim_provisioning(user.user_id)
        await self._complete_provisioning_by_id(user.user_id, tenant_id)
        return ResolvedIdentity(user.user_id, tenant_id, won)

    async def _active_member(self, tenant_id: str, user_id: str) -> bool:
        membership = await self.tenants.system_get_membership(tenant_id, user_id)
        tenant = await self.tenants.system_get_tenant(tenant_id)
        return bool(membership and membership.status == "active" and tenant)

    async def _upsert_user(self, incoming: User) -> User:
        now = iso()
        for _ in range(MAX_RETRIES):
            existing = await self.users.system_get(incoming.user_id)
            if existing is None:
                incoming.created_at = now
                incoming.last_sign_in_at = now
                try:
                    await self.users.system_create(incoming)
                    return incoming
                except Conflict:
                    await _backoff()
                    continue
            user, etag = existing
            user.email = incoming.email or user.email
            user.email_verified = incoming.email_verified
            user.display_name = incoming.display_name or user.display_name
            user.last_sign_in_at = now
            if incoming.tenant_id and not user.tenant_id:
                user.tenant_id = incoming.tenant_id
            try:
                await self.users.system_replace(user, etag)
                return user
            except PreconditionFailed:
                await _backoff()
                continue
        raise JrError("INTERNAL_ERROR", "User record is busy; retry.")

    async def _claim_provisioning(self, user_id: str) -> tuple[str, bool]:
        """Atomically record the tenant id this user will own; returns (tenantId, won)."""
        for _ in range(MAX_RETRIES):
            found = await self.users.system_get(user_id)
            assert found is not None
            user, etag = found
            if user.provisioned_tenant_id:
                return user.provisioned_tenant_id, False
            user.provisioned_tenant_id = f"t-u-{ulid().lower()}"
            try:
                await self.users.system_replace(user, etag)
                return user.provisioned_tenant_id, True
            except PreconditionFailed:
                await _backoff()
                continue
        raise JrError("INTERNAL_ERROR", "User record is busy; retry.")

    async def _complete_provisioning_by_id(self, user_id: str, tenant_id: str) -> None:
        found = await self.users.system_get(user_id)
        assert found is not None
        await self._complete_provisioning(found[0], tenant_id)

    async def _complete_provisioning(self, user: User, tenant_id: str) -> None:
        now = iso()
        display = (user.display_name or user.email.split("@")[0] or "Toko")[:80]
        tenant = Tenant(
            tenant_id=tenant_id,
            display_name=display,
            plan="free",
            settings=self.catalog.default_settings(),
            created_at=now,
            updated_at=now,
            created_by=user.user_id,
        )
        membership = Membership(
            tenant_id=tenant_id,
            user_id=user.user_id,
            email=user.email,
            created_at=now,
            updated_at=now,
        )
        created = await self.tenants.system_create_tenant(tenant, membership)
        grant = self.platform.plan("free").grant_credits
        if not created:
            # Repair an interrupted provisioning: owner membership and the one free grant.
            existing = await self.tenants.system_get_tenant(tenant_id)
            if existing is not None and existing.created_by == user.user_id:
                if await self.tenants.system_get_membership(tenant_id, user.user_id) is None:
                    await self.tenants.system_upsert_membership(membership)
                ctx = TenantContext.system_for(existing)
                if grant > 0 and not await self.ledger.has_grant(ctx, "free_plan_grant"):
                    await self.ledger.grant(ctx, grant, "free_plan_grant")
        if created:
            ctx = TenantContext.system_for(tenant)
            if grant > 0:
                await self.ledger.grant(ctx, grant, "free_plan_grant")
            await self.audit.record(
                ctx,
                "tenant.created",
                target=f"tenant:{tenant_id}",
                after={"plan": "free", "owner": user.user_id, "grantCredits": grant},
                actor_provider="entra",
            )
        for _ in range(MAX_RETRIES):
            found = await self.users.system_get(user.user_id)
            assert found is not None
            current, etag = found
            if current.tenant_id == tenant_id:
                return
            current.tenant_id = tenant_id
            try:
                await self.users.system_replace(current, etag)
                return
            except PreconditionFailed:
                await _backoff()
                continue

    # Demo seeding (FR-023) -----------------------------------------------------------------

    async def ensure_demo_tenant(self) -> bool:
        """Idempotently create `t-umkm-busari`, the demo owner membership and its grant."""
        now = iso()
        tenant = Tenant(
            tenant_id=DEMO_TENANT_ID,
            display_name=DEMO_TENANT_NAME,
            plan="demo",
            demo=True,
            settings=self.catalog.default_settings(),
            created_at=now,
            updated_at=now,
            created_by="system",
        )
        membership = Membership(
            tenant_id=DEMO_TENANT_ID,
            user_id=DEMO_USER_ID,
            email=DEMO_EMAIL,
            created_at=now,
            updated_at=now,
        )
        created = await self.tenants.system_create_tenant(tenant, membership)
        if not created:
            existing = await self.tenants.system_get_membership(DEMO_TENANT_ID, DEMO_USER_ID)
            if existing is None or existing.status != "active":
                await self.tenants.system_upsert_membership(membership)
            await self._align_demo_locale(tenant.settings.locale)
            return False
        ctx = TenantContext.system_for(tenant)
        await self.ledger.grant(ctx, self.platform.plan("demo").grant_credits, "demo_seed")
        await self.audit.record(
            ctx,
            "tenant.created",
            target=f"tenant:{DEMO_TENANT_ID}",
            after={"plan": "demo", "owner": DEMO_USER_ID},
            actor_provider="system",
        )
        return True

    async def _align_demo_locale(self, locale: str) -> None:
        """Re-seeding keeps the demo tenant on the platform UI default (constitution XII).

        Demo callers cannot change settings, so the demo tenant's locale is platform owned.
        """
        current = await self.tenants.system_get_tenant(DEMO_TENANT_ID)
        if current is None or current.settings.locale == locale:
            return
        ctx = TenantContext.system_for(current)
        before = current.settings.model_dump(by_alias=True)
        merged = current.settings.model_copy(update={"locale": locale})
        await self.tenants.update_settings(ctx, merged)
        await self.audit.record(
            ctx,
            "settings.updated",
            target=f"tenant:{DEMO_TENANT_ID}",
            before=before,
            after=merged.model_dump(by_alias=True),
            actor_provider="system",
        )

    # Settings (FR-024 to FR-026) -----------------------------------------------------------

    async def update_settings(self, ctx: TenantContext, patch: dict) -> Tenant:
        ctx.require("settings.update")
        tenant = await self.tenants.get(ctx)
        before = tenant.settings.model_dump(by_alias=True)
        merged = TenantSettings.model_validate({**before, **patch})
        # Catalog-driven, parity-aware validation of the changed engine fields only (005 FR-012).
        merged = self.catalog.validate(merged, set(patch))
        updated = await self.tenants.update_settings(ctx, merged)
        await self.audit.record(
            ctx,
            "settings.updated",
            target=f"tenant:{ctx.tenant_id}",
            before=before,
            after=merged.model_dump(by_alias=True),
        )
        return updated
