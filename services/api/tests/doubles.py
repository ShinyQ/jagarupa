"""In-process test doubles of the repository protocols. Test fixtures only, never a runtime mode
(constitution XIII); the same suites run live against dev Cosmos with `-m live` (T044)."""

from __future__ import annotations

import asyncio
import copy
from typing import Any

from app.core.errors import JrError
from app.db.errors import Conflict, PreconditionFailed
from app.runs.models import Run
from app.tenancy.models import Membership, Tenant, TenantSettings, User


def _c(doc: Any) -> Any:
    return copy.deepcopy(doc)


class MemTenantRepository:
    def __init__(self) -> None:
        self.tenants: dict[str, dict] = {}
        self.memberships: dict[tuple[str, str], dict] = {}

    async def system_get_tenant(self, tenant_id: str) -> Tenant | None:
        doc = self.tenants.get(tenant_id)
        return Tenant.model_validate(_c(doc)) if doc else None

    async def system_get_membership(self, tenant_id: str, user_id: str) -> Membership | None:
        doc = self.memberships.get((tenant_id, user_id))
        return Membership.model_validate(_c(doc)) if doc else None

    async def system_create_tenant(self, tenant: Tenant, membership: Membership) -> bool:
        await asyncio.sleep(0)
        if tenant.tenant_id in self.tenants:
            return False
        self.memberships[(membership.tenant_id, membership.user_id)] = membership.to_doc()
        await asyncio.sleep(0)
        if tenant.tenant_id in self.tenants:
            return False
        self.tenants[tenant.tenant_id] = tenant.to_doc()
        return True

    async def system_upsert_membership(self, membership: Membership) -> None:
        self.memberships[(membership.tenant_id, membership.user_id)] = membership.to_doc()

    async def get(self, ctx) -> Tenant:
        tenant = await self.system_get_tenant(ctx.tenant_id)
        if tenant is None:
            raise JrError("TENANT_FORBIDDEN")
        return tenant

    async def update_settings(self, ctx, settings: TenantSettings) -> Tenant:
        tenant = await self.get(ctx)
        tenant.settings = settings
        self.tenants[ctx.tenant_id] = tenant.to_doc()
        return tenant


class MemUserRepository:
    def __init__(self) -> None:
        self.users: dict[str, tuple[dict, int]] = {}

    async def system_get(self, user_id: str) -> tuple[User, str] | None:
        await asyncio.sleep(0)
        found = self.users.get(user_id)
        if not found:
            return None
        return User.model_validate(_c(found[0])), str(found[1])

    async def system_create(self, user: User) -> str:
        await asyncio.sleep(0)
        if user.user_id in self.users:
            raise Conflict(user.user_id)
        self.users[user.user_id] = (user.to_doc(), 1)
        return "1"

    async def system_replace(self, user: User, etag: str) -> str:
        await asyncio.sleep(0)
        current = self.users.get(user.user_id)
        if current is None or str(current[1]) != etag:
            raise PreconditionFailed(user.user_id)
        self.users[user.user_id] = (user.to_doc(), current[1] + 1)
        return str(current[1] + 1)


class MemRunRepository:
    def __init__(self) -> None:
        self.runs: dict[tuple[str, str], dict] = {}

    async def create(self, ctx, run: Run) -> None:
        assert run.tenantId == ctx.tenant_id
        key = (ctx.tenant_id, run.id)
        if key in self.runs:
            raise Conflict(run.id)
        self.runs[key] = run.model_dump()

    async def get(self, ctx, run_id: str) -> Run | None:
        doc = self.runs.get((ctx.tenant_id, run_id))
        return Run.model_validate(_c(doc)) if doc else None

    async def list(self, ctx, limit: int = 20) -> list[Run]:
        docs = [d for (t, _), d in self.runs.items() if t == ctx.tenant_id]
        docs.sort(key=lambda d: d["createdAt"], reverse=True)
        return [Run.model_validate(_c(d)) for d in docs[:limit]]

    async def update(self, ctx, run: Run) -> None:
        assert run.tenantId == ctx.tenant_id
        self.runs[(ctx.tenant_id, run.id)] = run.model_dump()

    async def system_list_unfinished(self) -> list[Run]:
        return [
            Run.model_validate(_c(d))
            for d in self.runs.values()
            if d["state"] in ("queued", "running")
        ]


class MemEventRepository:
    def __init__(self) -> None:
        self.events: dict[str, dict[int, dict]] = {}

    async def create(self, doc: dict[str, Any]) -> None:
        await asyncio.sleep(0)
        bucket = self.events.setdefault(doc["runId"], {})
        if doc["seq"] in bucket:
            raise Conflict(doc["id"])
        bucket[doc["seq"]] = _c(doc)

    async def list_after(self, run_id: str, after_seq: int) -> list[dict[str, Any]]:
        bucket = self.events.get(run_id, {})
        return [_c(bucket[s]) for s in sorted(bucket) if s > after_seq]

    async def last_seq(self, run_id: str) -> int:
        return max(self.events.get(run_id, {0: None}))

    def expire(self, run_id: str) -> None:
        self.events.pop(run_id, None)


class MemLedgerRepository:
    def __init__(self) -> None:
        self.balances: dict[str, tuple[dict, int]] = {}
        self.entries: dict[str, list[dict]] = {}

    async def get_balance(self, ctx) -> dict[str, Any] | None:
        await asyncio.sleep(0)
        found = self.balances.get(ctx.tenant_id)
        if not found:
            return None
        return {**_c(found[0]), "_etag": str(found[1])}

    async def create_balance(self, ctx, doc: dict[str, Any]) -> None:
        if ctx.tenant_id in self.balances:
            raise Conflict("balance")
        self.balances[ctx.tenant_id] = ({**doc, "tenantId": ctx.tenant_id, "id": "balance"}, 1)

    async def replace_balance(self, ctx, doc: dict[str, Any], etag: str) -> None:
        await asyncio.sleep(0)
        current = self.balances.get(ctx.tenant_id)
        if current is None or str(current[1]) != etag:
            raise PreconditionFailed("balance")
        body = {k: v for k, v in doc.items() if k != "_etag"}
        self.balances[ctx.tenant_id] = (body, current[1] + 1)

    async def add_entry(self, ctx, entry: dict[str, Any]) -> None:
        self.entries.setdefault(ctx.tenant_id, []).append({**_c(entry), "tenantId": ctx.tenant_id})

    async def list_entries(self, ctx, limit: int = 20, run_id: str | None = None) -> list[dict]:
        items = [
            e for e in self.entries.get(ctx.tenant_id, []) if not run_id or e["runId"] == run_id
        ]
        return _c(list(reversed(items))[:limit])


class MemAuditRepository:
    def __init__(self) -> None:
        self.entries: list[dict] = []

    async def add(self, ctx, entry: dict[str, Any]) -> None:
        self.entries.append({**_c(entry), "tenantId": ctx.tenant_id})

    async def list(self, ctx, limit: int = 50) -> list[dict]:
        return [e for e in self.entries if e["tenantId"] == ctx.tenant_id][-limit:]


class FakeCallerVerifier:
    TOKEN = "trusted-web-token"

    def verify(self, token: str) -> dict[str, Any]:
        if token != self.TOKEN:
            raise JrError("UNAUTHENTICATED")
        return {"oid": "00000000-0000-0000-0000-00000000web1"}
