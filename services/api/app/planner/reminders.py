"""Reminder job (feature 014, research R14, FR-040 to FR-042, T060).

Driven by the dispatcher loop: once per tenant and local day, after `notBeforeLocalHour` in the
tenant time zone:
- `moment_upcoming`: moments (calendar and custom) within `momentUpcomingDays` that no active
  plan item covers, when the tenant keeps moment reminders on;
- `plan_items_waiting`: moments within `itemsWaitingDays` with items `ready` for approval.
Ids are deterministic per occurrence (and plan), so reruns never duplicate a reminder.
"""

from __future__ import annotations

import logging
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from app.core.telemetry import span
from app.planner import notify, occurrences
from app.tenancy.context import TenantContext

if TYPE_CHECKING:
    from app.planner.core import PlannerCore

logger = logging.getLogger(__name__)


class ReminderJob:
    def __init__(self, core: PlannerCore) -> None:
        self.core = core
        self._done: dict[str, date] = {}

    async def run(self, *, force: bool = False) -> int:
        sent = 0
        with span("jr.planner.reminders") as current:
            for tenant_id in await self.core.repo.system_reminder_tenants():
                try:
                    sent += await self.run_tenant(tenant_id, force=force)
                except Exception:  # noqa: BLE001 - one tenant never stops the others
                    logger.exception("planner reminders failed for a tenant")
            current.set_attribute("jagarupa.items", sent)
        return sent

    async def run_tenant(self, tenant_id: str, *, force: bool = False) -> int:
        tenant = await self.core.tenants.system_get_tenant(tenant_id)
        if tenant is None or tenant.status == "suspended":
            return 0
        ctx = TenantContext.system_for(tenant)
        settings, _ = await self.core.settings_doc(ctx)
        tz = settings["timeZone"]
        local = self.core.now().astimezone(ZoneInfo(tz))
        today = local.date()
        if not force:
            if local.hour < self.core.config.reminders.not_before_local_hour:
                return 0
            if self._done.get(tenant_id) == today:
                return 0
        self._done[tenant_id] = today
        plans = [d for d, _ in await self.core.repo.list_plans(ctx, "active")]
        sent = 0
        if settings.get("momentReminders", True):
            sent += await self._upcoming(ctx, settings, plans, today)
        sent += await self._waiting(ctx, plans, today)
        return sent

    async def _upcoming(
        self, ctx: TenantContext, settings: dict[str, Any], plans: list[dict], today: date
    ) -> int:
        days = self.core.config.reminders.moment_upcoming_days
        covered = {
            i["occurrenceId"]
            for p in plans
            for i in p.get("items", [])
            if i.get("state") not in ("cancelled", "draft")
        }
        custom = await self.core.repo.list_custom(ctx)
        horizon = today + timedelta(days=days)
        months = occurrences.months_between(
            (today.year, today.month), (horizon.year, horizon.month)
        )
        sent = 0
        for occ in occurrences.resolve(
            self.core.calendar,
            f"{today.year:04d}-{today.month:02d}",
            min(3, months + 1),
            province=settings.get("province"),
            custom_moments=custom,
            buffer_days=self.core.buffer_days,
            custom_timing=self.core.custom_timing,
        ):
            if occ.date is None or occ.occurrence_id in covered:
                continue
            left = (occ.date - today).days
            if not 0 <= left <= days:
                continue
            moment_id = occ.moment_id or "custom"
            name_key = occ.name_key if occ.moment_id else notify.GENERIC_CUSTOM_KEY
            if await notify.send(
                ctx,
                "moment_upcoming",
                occ.occurrence_id,
                {
                    "momentNameKey": name_key,
                    "date": occ.date.isoformat(),
                    "daysLeft": left,
                    "dateStatus": occ.date_status,
                },
                moment_id=moment_id,
            ):
                sent += 1
        return sent

    async def _waiting(self, ctx: TenantContext, plans: list[dict], today: date) -> int:
        days = self.core.config.reminders.items_waiting_days
        sent = 0
        for plan in plans:
            groups: dict[str, list[dict[str, Any]]] = {}
            for item in plan.get("items", []):
                if item.get("state") == "ready":
                    groups.setdefault(item["occurrenceId"], []).append(item)
            for occurrence_id, items in groups.items():
                when = date.fromisoformat(items[0]["occurrenceDate"])
                left = (when - today).days
                if not 0 <= left <= days:
                    continue
                moment_id, name_key = notify.moment_key(items[0])
                if await notify.send(
                    ctx,
                    "plan_items_waiting",
                    f"{plan['id']}:{occurrence_id}",
                    {
                        "momentNameKey": name_key,
                        "date": when.isoformat(),
                        "daysLeft": left,
                        "count": len(items),
                        "dateStatus": items[0].get("dateStatus") or "set",
                    },
                    plan_id=plan["id"],
                    moment_id=moment_id,
                ):
                    sent += 1
        return sent
