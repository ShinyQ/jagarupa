"""Seeded email + password sign-in (constitution v2.1.0, 001 FR-005a).

Dev and hackathon only, behind `PASSWORD_LOGIN_ENABLED`. Accounts are created by
`scripts/seed_password_users.py`; there is no sign-up or reset path. Each account is a `users`
document with `provider: "password"`, id `user_id_for("password", email)` and an argon2id hash.
Tenant and role come from the stored membership exactly like Entra ID users, so the web writes the
same non-demo session and the api re-checks the membership on every request.

Verification always runs one argon2 verify (a fixed dummy hash for unknown emails) so the answer
time does not reveal whether an account exists. Attempts are limited per email and per client
address in memory (the api runs exactly one replica) and every attempt is audited as
`auth.password_login` in the `_platform` partition (hashed email, never the password).
"""

from __future__ import annotations

import asyncio
import hashlib
import logging
import secrets
import string
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

from app.core.config import Settings
from app.core.errors import JrError
from app.core.ids import iso, user_id_for
from app.db.errors import Conflict, PreconditionFailed
from app.tenancy.audit import AuditWriter
from app.tenancy.context import TenantContext
from app.tenancy.models import Membership, Tenant, User
from app.tenancy.repository import TenantRepository, UserRepository

logger = logging.getLogger(__name__)

PASSWORD_ISSUER = "password"
ATTEMPT_LIMIT = 5
ATTEMPT_WINDOW_S = 15 * 60.0
MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 256
PLATFORM_PARTITION = "_platform"
_PLATFORM_TENANT = Tenant(tenant_id=PLATFORM_PARTITION, display_name="platform")

# argon2id (RFC 9106 second recommended profile, memory-hard; about 50 ms per verify).
_hasher = PasswordHasher(time_cost=3, memory_cost=64 * 1024, parallelism=2, hash_len=32)
_dummy_hash: str | None = None


def normalize_email(email: str) -> str:
    return email.strip().lower()


def password_user_id(email: str) -> str:
    """Deterministic id, mirrored by the web (`passwordUserId` in `lib/auth/password.ts`)."""
    return user_id_for(PASSWORD_ISSUER, normalize_email(email))


def hash_password(password: str) -> str:
    if not MIN_PASSWORD_LENGTH <= len(password) <= MAX_PASSWORD_LENGTH:
        raise ValueError(
            f"Password must be {MIN_PASSWORD_LENGTH} to {MAX_PASSWORD_LENGTH} characters."
        )
    return _hasher.hash(password)


def verify_password(stored_hash: str | None, password: str) -> bool:
    """Constant-work verify: unknown accounts verify against a dummy hash and return False."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = _hasher.hash(secrets.token_urlsafe(24))
    target = stored_hash or _dummy_hash
    try:
        ok = _hasher.verify(target, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False
    return ok and stored_hash is not None


def needs_rehash(stored_hash: str) -> bool:
    try:
        return _hasher.check_needs_rehash(stored_hash)
    except InvalidHashError:
        return False


def generate_password(length: int = 20) -> str:
    """Random password with at least one lower, upper, digit and symbol (seeding only)."""
    alphabet = string.ascii_letters + string.digits + "-_.!@#%"
    while True:
        value = "".join(secrets.choice(alphabet) for _ in range(max(length, 16)))
        if (
            any(c.islower() for c in value)
            and any(c.isupper() for c in value)
            and any(c.isdigit() for c in value)
            and any(c in "-_.!@#%" for c in value)
        ):
            return value


def _digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()[:16]


class LoginRateLimiter:
    """Sliding window of failed attempts per key (`email:<hash>`, `ip:<address>`).

    `acquire` reserves a slot in every bucket before the hash is verified, so parallel guesses
    cannot outrun the limit; `release` returns the slot after a successful sign-in, so only
    failures count. Single api replica, memory only.
    """

    def __init__(
        self,
        limit: int = ATTEMPT_LIMIT,
        window_s: float = ATTEMPT_WINDOW_S,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.limit = limit
        self.window_s = window_s
        self.clock = clock
        self._hits: dict[str, deque[float]] = {}

    def _trim(self, key: str, now: float) -> deque[float]:
        hits = self._hits.setdefault(key, deque())
        while hits and now - hits[0] >= self.window_s:
            hits.popleft()
        return hits

    def acquire(self, keys: list[str]) -> float | None:
        """Reserve one attempt in every bucket; None (nothing reserved) when any is full."""
        now = self.clock()
        if len(self._hits) > 10_000:
            for k in [k for k, q in self._hits.items() if not q or now - q[-1] > self.window_s]:
                self._hits.pop(k, None)
        buckets = [self._trim(k, now) for k in keys]
        if any(len(b) >= self.limit for b in buckets):
            return None
        for b in buckets:
            b.append(now)
        return now

    def release(self, keys: list[str], stamp: float) -> None:
        for key in keys:
            hits = self._hits.get(key)
            if hits is not None:
                try:
                    hits.remove(stamp)
                except ValueError:
                    pass


@dataclass(frozen=True)
class PasswordLoginResult:
    user_id: str
    active_tenant_id: str | None
    email: str
    display_name: str


@dataclass(frozen=True)
class SeedOutcome:
    user_id: str
    tenant_id: str | None
    created: bool


class PasswordAuthService:
    def __init__(
        self,
        *,
        users: UserRepository,
        tenants: TenantRepository,
        audit: AuditWriter,
        settings: Settings,
        limiter: LoginRateLimiter | None = None,
    ) -> None:
        self.users = users
        self.tenants = tenants
        self.audit = audit
        self.settings = settings
        self.limiter = limiter or LoginRateLimiter()

    @property
    def enabled(self) -> bool:
        return self.settings.password_login_on

    async def _audit(
        self, user_id: str, email: str, outcome: str, reason: str | None, request_id: str
    ) -> None:
        ctx = TenantContext(
            tenant_id=PLATFORM_PARTITION,
            user_id=user_id,
            tenant=_PLATFORM_TENANT,
            roles=(),
            request_id=request_id,
        )
        after: dict[str, str] = {"outcome": outcome, "emailHash": _digest(email)}
        if reason:
            after["reason"] = reason
        await self.audit.record(
            ctx,
            "auth.password_login",
            target=f"user:{user_id}",
            after=after,
            actor_provider="password",
        )

    async def login(
        self, email: str, password: str, client_ip: str | None, request_id: str
    ) -> PasswordLoginResult:
        if not self.enabled:
            raise JrError("PASSWORD_LOGIN_DISABLED")
        email = normalize_email(email)
        user_id = password_user_id(email)
        email_key = f"email:{_digest(email)}"
        keys = [email_key, f"ip:{(client_ip or 'unknown').strip()[:64]}"]
        stamp = self.limiter.acquire(keys)
        if stamp is None:
            await self._audit(user_id, email, "failure", "rate_limited", request_id)
            raise JrError("RATE_LIMITED")

        found = await self.users.system_get(user_id)
        user = found[0] if found else None
        stored = user.password_hash if user is not None and user.provider == "password" else None
        ok = await asyncio.to_thread(verify_password, stored, password[:MAX_PASSWORD_LENGTH])
        if not ok or user is None:
            await self._audit(user_id, email, "failure", "invalid_credentials", request_id)
            raise JrError("INVALID_CREDENTIALS")

        self.limiter.release(keys, stamp)
        await self._touch(user_id, password if stored and needs_rehash(stored) else None)
        tenant_id = user.tenant_id
        if tenant_id is not None and not await self._active_member(tenant_id, user_id):
            tenant_id = None
        await self._audit(user_id, email, "success", None, request_id)
        return PasswordLoginResult(
            user_id=user_id,
            active_tenant_id=tenant_id,
            email=user.email or email,
            display_name=user.display_name or email.split("@")[0],
        )

    async def _active_member(self, tenant_id: str, user_id: str) -> bool:
        membership = await self.tenants.system_get_membership(tenant_id, user_id)
        tenant = await self.tenants.system_get_tenant(tenant_id)
        return bool(membership and membership.status == "active" and tenant)

    async def _touch(self, user_id: str, rehash_password: str | None) -> None:
        """Best effort: record the sign-in time (and upgrade the hash parameters if needed)."""
        try:
            found = await self.users.system_get(user_id)
            if found is None:
                return
            user, etag = found
            user.last_sign_in_at = iso()
            if rehash_password is not None:
                user.password_hash = _hasher.hash(rehash_password)
            await self.users.system_replace(user, etag)
        except PreconditionFailed:
            return
        except Exception:  # noqa: BLE001 - sign-in must not fail on bookkeeping
            logger.exception("Could not update password user %s", user_id)

    # Seeding (scripts/seed_password_users.py) ----------------------------------------------

    async def ensure_membership(self, *, email: str, tenant_id: str | None) -> None:
        """Idempotent active owner membership for a seeded account (no-op without a tenant)."""
        if tenant_id is None:
            return
        email = normalize_email(email)
        user_id = password_user_id(email)
        now = iso()
        if await self.tenants.system_get_tenant(tenant_id) is None:
            raise RuntimeError(f"Tenant {tenant_id} does not exist; seed it first.")
        existing = await self.tenants.system_get_membership(tenant_id, user_id)
        if existing is None or existing.status != "active" or "owner" not in existing.roles:
            await self.tenants.system_upsert_membership(
                Membership(
                    tenant_id=tenant_id,
                    user_id=user_id,
                    email=email,
                    roles=["owner"],
                    created_at=existing.created_at if existing else now,
                    updated_at=now,
                )
            )

    async def seed_user(
        self,
        *,
        email: str,
        password: str,
        display_name: str,
        tenant_id: str | None,
    ) -> SeedOutcome:
        """Idempotent upsert: account, argon2id hash, and (with a tenant) an active owner
        membership. The tenant must already exist; the password is always reset to `password`."""
        email = normalize_email(email)
        user_id = password_user_id(email)
        password_hash = hash_password(password)
        now = iso()
        await self.ensure_membership(email=email, tenant_id=tenant_id)
        for _ in range(10):
            found = await self.users.system_get(user_id)
            if found is None:
                user = User(
                    user_id=user_id,
                    provider="password",
                    issuer=PASSWORD_ISSUER,
                    subject=email,
                    email=email,
                    email_verified=True,
                    display_name=display_name[:120],
                    tenant_id=tenant_id,
                    password_hash=password_hash,
                    created_at=now,
                )
                try:
                    await self.users.system_create(user)
                    return SeedOutcome(user_id, tenant_id, True)
                except Conflict:
                    continue
            user, etag = found
            user.provider = "password"
            user.issuer = PASSWORD_ISSUER
            user.subject = email
            user.email = email
            user.email_verified = True
            user.display_name = display_name[:120]
            user.tenant_id = tenant_id
            user.password_hash = password_hash
            try:
                await self.users.system_replace(user, etag)
                return SeedOutcome(user_id, tenant_id, False)
            except PreconditionFailed:
                continue
        raise RuntimeError(f"User record {user_id} is busy; retry.")
