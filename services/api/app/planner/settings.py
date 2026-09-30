"""Calendar view, planner settings and custom moments (feature 014, T031, T067).

Settings (`planner-settings`) and custom moments (`cm-`) live in the tenant partition of
`jr/tenants`. Demo sessions may read but never write them (`DEMO_READ_ONLY`). Custom moment names
pass the G1 input gate (`CUSTOM_MOMENT_BLOCKED`) and never reach traces or notifications.
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

from app.core.errors import JrError
from app.core.ids import iso
from app.core.telemetry import span
from app.db.errors import PreconditionFailed
from app.guardrails.input_gate import GateInput, run_gate
from app.planner import occurrences
from app.planner.core import new_id

if TYPE_CHECKING:
    from app.planner.core import PlannerCore
    from app.planner.models import CustomMoment, PlannerSettings
    from app.tenancy.context import TenantContext

UNFINISHED = frozenset(
    {"draft", "scheduled", "admitting", "waiting_credits", "queued", "running", "needs_attention"}
)


class PlannerSettingsService:
    def __init__(self, core: PlannerCore) -> None:
        self.core = core

    # Calendar ---------------------------------------------------------------------------------

    async def covered(self, ctx: TenantContext) -> set[str]:
        return {
            i["occurrenceId"]
            for plan, _ in await self.core.repo.list_plans(ctx, "active")
            for i in plan.get("items", [])
            if i.get("state") != "cancelled"
        }

    async def calendar(self, ctx: TenantContext, from_month: str | None, months: int) -> dict:
        settings, _ = await self.core.settings_doc(ctx)
        tz = settings["timeZone"]
        today = self.core.today(tz)
        current = (today.year, today.month)
        start = from_month or f"{today.year:04d}-{today.month:02d}"
        ahead = occurrences.months_between(current, occurrences.parse_month(start))
        if ahead < 0 or ahead > self.core.config.limits.view_months_ahead:
            raise JrError("PLANNER_PERIOD_INVALID")
        with span("jr.planner.calendar", tenant=ctx.tenant_id):
            found = occurrences.resolve(
                self.core.calendar,
                start,
                months,
                province=settings.get("province"),
                custom_moments=await self.core.repo.list_custom(ctx),
                buffer_days=self.core.buffer_days,
                custom_timing=self.core.custom_timing,
            )
            covered = await self.covered(ctx)
        return {
            "calendarVersion": self.core.calendar.version,
            "timeZone": tz,
            "fromMonth": start,
            "months": months,
            "occurrences": [o.view(o.occurrence_id in covered) for o in found][:200],
        }

    # Settings ---------------------------------------------------------------------------------

    async def get_settings(self, ctx: TenantContext) -> dict[str, Any]:
        doc, etag = await self.core.settings_doc(ctx)
        out = dict(doc)
        if etag:
            out["etag"] = etag
        return out

    async def put_settings(
        self, ctx: TenantContext, body: PlannerSettings, if_match: str | None
    ) -> dict[str, Any]:
        if ctx.demo:
            raise JrError("DEMO_READ_ONLY")
        ctx.require("settings.update")
        _, current = await self.core.settings_doc(ctx)
        if current is not None and if_match is not None and if_match != current:
            raise JrError("PLAN_STALE", details={"etag": current})
        doc = {
            "timeZone": body.timeZone,
            "province": body.province,
            "momentReminders": body.momentReminders,
            "updatedAt": iso(),
            "updatedBy": ctx.user_id,
        }
        try:
            etag = await self.core.repo.put_settings(ctx, doc, if_match or current)
        except PreconditionFailed as exc:
            raise JrError("PLAN_STALE") from exc
        return {
            "timeZone": body.timeZone,
            "province": body.province,
            "momentReminders": body.momentReminders,
            "etag": etag,
        }

    # Custom moments ---------------------------------------------------------------------------

    async def _in_use(self, ctx: TenantContext) -> set[str]:
        used: set[str] = set()
        for plan, _ in await self.core.repo.list_plans(ctx):
            if plan.get("state") not in ("draft", "active"):
                continue
            for item in plan.get("items", []):
                if item.get("customMomentId") and item.get("state") in UNFINISHED:
                    used.add(item["customMomentId"])
        return used

    @staticmethod
    def _view(doc: dict[str, Any], used: set[str]) -> dict[str, Any]:
        out = {
            "customMomentId": doc["id"],
            "name": doc["name"],
            "date": doc["date"],
            "inUse": doc["id"] in used,
            "createdAt": doc.get("createdAt"),
        }
        if doc.get("endDate"):
            out["endDate"] = doc["endDate"]
        return out

    async def list_custom(self, ctx: TenantContext) -> dict[str, Any]:
        used = await self._in_use(ctx)
        return {"items": [self._view(d, used) for d in await self.core.repo.list_custom(ctx)]}

    async def _validate(self, ctx: TenantContext, body: CustomMoment) -> None:
        settings, _ = await self.core.settings_doc(ctx)
        today = self.core.today(settings["timeZone"])
        limits = self.core.config.limits
        name = body.name.strip()
        if not name:
            raise JrError("CUSTOM_MOMENT_INVALID", details={"field": "name"})
        if body.date < today:
            raise JrError("CUSTOM_MOMENT_INVALID", details={"field": "date"})
        last = date(today.year + 1, today.month, 1) - timedelta(days=1)
        if body.date > last or body.date > today + timedelta(days=366):
            raise JrError("CUSTOM_MOMENT_INVALID", details={"field": "date"})
        if body.endDate is not None and (
            body.endDate < body.date
            or (body.endDate - body.date).days + 1 > limits.custom_range_max_days
        ):
            raise JrError("CUSTOM_MOMENT_INVALID", details={"field": "endDate"})
        decision = await run_gate(
            self.core.gate,
            GateInput(
                tenant_id=ctx.tenant_id,
                user_id=ctx.user_id,
                run_kind="planner_custom_moment",
                text_fields={"name": name},
                locale=ctx.tenant.settings.locale,
            ),
            self.core.settings.g1_timeout_seconds,
        )
        if decision.error:
            raise JrError("G1_UNAVAILABLE")
        if not decision.allow:
            await self.core.audit.record(
                ctx,
                "g1.blocked",
                target="planner:custom_moment",
                after={"reasonCode": decision.reason_code, "gateVersion": decision.gate_version},
            )
            raise JrError("CUSTOM_MOMENT_BLOCKED", details={"reasonCode": decision.reason_code})

    def _write_guard(self, ctx: TenantContext) -> None:
        if ctx.demo:
            raise JrError("DEMO_READ_ONLY")
        ctx.require("runs.start")

    async def create_custom(self, ctx: TenantContext, body: CustomMoment) -> dict[str, Any]:
        self._write_guard(ctx)
        existing = await self.core.repo.list_custom(ctx)
        limit = self.core.config.limits.max_custom_moments
        if len(existing) >= limit:
            raise JrError("CUSTOM_MOMENT_LIMIT", details={"max": limit})
        await self._validate(ctx, body)
        doc = {
            "id": new_id("cm"),
            "name": body.name.strip(),
            "date": body.date.isoformat(),
            "endDate": body.endDate.isoformat() if body.endDate else None,
            "createdAt": iso(),
            "createdBy": ctx.user_id,
        }
        await self.core.repo.put_custom(ctx, doc)
        return self._view(doc, set())

    async def update_custom(
        self, ctx: TenantContext, custom_id: str, body: CustomMoment
    ) -> dict[str, Any]:
        self._write_guard(ctx)
        doc = await self.core.repo.get_custom(ctx, custom_id)
        if doc is None:
            raise JrError("CUSTOM_MOMENT_NOT_FOUND")
        used = await self._in_use(ctx)
        date_changed = body.date.isoformat() != doc["date"] or (
            (body.endDate.isoformat() if body.endDate else None) != doc.get("endDate")
        )
        if custom_id in used and date_changed:
            raise JrError("CUSTOM_MOMENT_IN_USE")
        await self._validate(ctx, body)
        doc.update(
            {
                "name": body.name.strip(),
                "date": body.date.isoformat(),
                "endDate": body.endDate.isoformat() if body.endDate else None,
                "updatedAt": iso(),
            }
        )
        await self.core.repo.put_custom(ctx, doc)
        return self._view(doc, used)

    async def delete_custom(self, ctx: TenantContext, custom_id: str) -> None:
        self._write_guard(ctx)
        if await self.core.repo.get_custom(ctx, custom_id) is None:
            raise JrError("CUSTOM_MOMENT_NOT_FOUND")
        if custom_id in await self._in_use(ctx):
            raise JrError("CUSTOM_MOMENT_IN_USE")
        await self.core.repo.delete_custom(ctx, custom_id)
