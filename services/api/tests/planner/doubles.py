"""In-process double of the planner repository protocol (test only, not a runtime mode).

Records the partition of every tenant operation (`calls`) so tests can assert that tenant work
always uses the session tenant, like the 001 recording Cosmos double."""

from __future__ import annotations

import copy
import itertools
from typing import Any

from app.db.errors import PreconditionFailed
from app.planner.repository import PLAN_TYPE

_etags = itertools.count(1)


def _etag() -> str:
    return f'"e{next(_etags)}"'


class MemPlannerRepository:
    def __init__(self) -> None:
        self.plans: dict[tuple[str, str], tuple[dict[str, Any], str]] = {}
        self.settings: dict[str, tuple[dict[str, Any], str]] = {}
        self.custom: dict[tuple[str, str], dict[str, Any]] = {}
        self.calls: list[tuple[str, str]] = []

    def _rec(self, ctx, op: str) -> str:
        self.calls.append((op, ctx.tenant_id))
        return ctx.tenant_id

    async def get_plan(self, ctx, plan_id):
        found = self.plans.get((self._rec(ctx, "get_plan"), plan_id))
        if found is None:
            return None
        doc, etag = found
        return copy.deepcopy(doc), etag

    async def create_plan(self, ctx, doc):
        tenant = self._rec(ctx, "create_plan")
        etag = _etag()
        self.plans[(tenant, doc["id"])] = (
            copy.deepcopy({**doc, "tenantId": tenant, "type": PLAN_TYPE}),
            etag,
        )
        return etag

    async def replace_plan(self, ctx, doc, etag):
        tenant = self._rec(ctx, "replace_plan")
        key = (tenant, doc["id"])
        found = self.plans.get(key)
        if found is None or found[1] != etag:
            raise PreconditionFailed(doc["id"])
        new = _etag()
        self.plans[key] = (copy.deepcopy({**doc, "tenantId": tenant, "type": PLAN_TYPE}), new)
        return new

    async def delete_plan(self, ctx, plan_id, etag):
        key = (self._rec(ctx, "delete_plan"), plan_id)
        found = self.plans.get(key)
        if found is None:
            return
        if found[1] != etag:
            raise PreconditionFailed(plan_id)
        del self.plans[key]

    async def list_plans(self, ctx, state=None):
        tenant = self._rec(ctx, "list_plans")
        out = [
            (copy.deepcopy(d), e)
            for (t, _), (d, e) in self.plans.items()
            if t == tenant and (state is None or d.get("state") == state)
        ]
        out.sort(key=lambda x: x[0]["createdAt"], reverse=True)
        return out[:50]

    async def get_settings(self, ctx):
        found = self.settings.get(self._rec(ctx, "get_settings"))
        return (copy.deepcopy(found[0]), found[1]) if found else None

    async def put_settings(self, ctx, doc, if_match):
        tenant = self._rec(ctx, "put_settings")
        found = self.settings.get(tenant)
        if (found is None and if_match) or (found is not None and found[1] != if_match):
            raise PreconditionFailed("planner-settings")
        etag = _etag()
        self.settings[tenant] = ({**copy.deepcopy(doc), "tenantId": tenant}, etag)
        return etag

    async def list_custom(self, ctx):
        tenant = self._rec(ctx, "list_custom")
        docs = [copy.deepcopy(d) for (t, _), d in self.custom.items() if t == tenant]
        return sorted(docs, key=lambda d: (d["date"], d["id"]))

    async def get_custom(self, ctx, custom_id):
        found = self.custom.get((self._rec(ctx, "get_custom"), custom_id))
        return copy.deepcopy(found) if found else None

    async def put_custom(self, ctx, doc):
        tenant = self._rec(ctx, "put_custom")
        self.custom[(tenant, doc["id"])] = {**copy.deepcopy(doc), "tenantId": tenant}

    async def delete_custom(self, ctx, custom_id):
        self.custom.pop((self._rec(ctx, "delete_custom"), custom_id), None)

    async def system_due_plans(self, now_iso):
        rows = [
            d
            for d, _ in self.plans.values()
            if d.get("state") == "active" and d.get("nextDueAt") and d["nextDueAt"] <= now_iso
        ]
        rows.sort(key=lambda d: (d["nextDueAt"], d["id"]))
        return [(d["tenantId"], d["id"]) for d in rows]

    async def system_active_plans(self):
        return [
            (d["tenantId"], d["id"]) for d, _ in self.plans.values() if d.get("state") == "active"
        ]

    async def system_reminder_tenants(self):
        tenants = set(self.settings) | {t for t, _ in await self.system_active_plans()}
        return sorted(tenants)
