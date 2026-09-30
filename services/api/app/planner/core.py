"""Planner core: shared dependencies and plan document helpers (feature 014).

`PlannerCore` is built once by the composition root. Every tenant operation receives the
`TenantContext` from the caller (request) or from the plan owner's re-resolved membership
(dispatcher); no function here accepts a raw tenant id from a request.
"""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import TYPE_CHECKING, Any
from zoneinfo import ZoneInfo

from app.core.errors import JrError
from app.core.ids import iso, ulid
from app.db.errors import PreconditionFailed
from app.planner import occurrences
from app.planner.models import UNSTARTED_STATES

if TYPE_CHECKING:
    from app.campaign.deps import CampaignDeps
    from app.core.config import Settings
    from app.guardrails.input_gate import InputGate
    from app.planner.calendar import MomentCalendar
    from app.planner.config import PlannerConfig
    from app.planner.repository import PlannerRepository
    from app.runs.service import RunService
    from app.tenancy.audit import AuditWriter
    from app.tenancy.context import TenantContext
    from app.tenancy.repository import TenantRepository

logger = logging.getLogger(__name__)

DEFAULT_SETTINGS: dict[str, Any] = {
    "timeZone": "Asia/Jakarta",
    "province": None,
    "momentReminders": True,
}
SCHEDULABLE = frozenset({"scheduled", "waiting_credits"})
MAX_WRITE_RETRIES = 5


def utcnow() -> datetime:
    return datetime.now(UTC)


def new_id(prefix: str) -> str:
    return f"{prefix}-{ulid()}"


def iso_at(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


@dataclass
class PlannerCore:
    settings: Settings
    config: PlannerConfig
    calendar: MomentCalendar
    repo: PlannerRepository
    runs: RunService
    tenants: TenantRepository
    audit: AuditWriter
    gate: InputGate
    campaign: CampaignDeps | None
    clock: Callable[[], datetime] = utcnow
    # Set by the dispatcher so state changes can request an extra tick (FR-027).
    kick: Callable[[], None] = field(default=lambda: None)

    # Time -------------------------------------------------------------------------------------

    def now(self) -> datetime:
        return self.clock()

    def today(self, tz: str) -> date:
        return occurrences.today_in(tz, self.now())

    def local_midnight(self, day: date, tz: str) -> datetime:
        return datetime.combine(day, time(0, 0), ZoneInfo(tz))

    @property
    def buffer_days(self) -> int:
        return self.config.schedule.approval_buffer_days

    @property
    def custom_timing(self) -> tuple[int, int]:
        schedule = self.config.schedule
        return schedule.custom_window_days_before, schedule.custom_lead_days

    @property
    def tick_seconds(self) -> int:
        return self.settings.planner_tick_s or self.config.dispatch.tick_seconds

    @property
    def global_max_inflight(self) -> int:
        return self.settings.planner_global_max_inflight or self.config.dispatch.global_max_inflight

    # Settings and custom moments -------------------------------------------------------------

    async def settings_doc(self, ctx: TenantContext) -> tuple[dict[str, Any], str | None]:
        found = await self.repo.get_settings(ctx)
        if found is None:
            return dict(DEFAULT_SETTINGS), None
        doc, etag = found
        merged = {**DEFAULT_SETTINGS, **{k: doc.get(k) for k in DEFAULT_SETTINGS if k in doc}}
        return merged, etag

    async def time_zone(self, ctx: TenantContext) -> str:
        return (await self.settings_doc(ctx))[0]["timeZone"]

    async def occurrence(
        self, ctx: TenantContext, occurrence_id: str, settings: dict[str, Any] | None = None
    ) -> occurrences.Occurrence | None:
        settings = settings or (await self.settings_doc(ctx))[0]
        custom = await self.repo.list_custom(ctx) if occurrence_id.startswith("cm-") else []
        return occurrences.find(
            self.calendar,
            occurrence_id,
            province=settings.get("province"),
            custom_moments=custom,
            buffer_days=self.buffer_days,
            custom_timing=self.custom_timing,
        )

    # Plans ------------------------------------------------------------------------------------

    async def load(self, ctx: TenantContext, plan_id: str) -> tuple[dict[str, Any], str]:
        found = await self.repo.get_plan(ctx, plan_id)
        if found is None:
            raise JrError("PLAN_NOT_FOUND")
        return found

    async def save(self, ctx: TenantContext, doc: dict[str, Any], etag: str) -> str:
        doc["updatedAt"] = iso()
        try:
            return await self.repo.replace_plan(ctx, doc, etag)
        except PreconditionFailed as exc:
            raise JrError("PLAN_STALE") from exc

    async def mutate(
        self,
        ctx: TenantContext,
        plan_id: str,
        change: Callable[[dict[str, Any]], Awaitable[bool] | bool],
    ) -> tuple[dict[str, Any], str] | None:
        """System write with retries on concurrent edits: `change` mutates the fresh doc and
        returns False to skip the write. None when the plan is gone."""
        for _ in range(MAX_WRITE_RETRIES):
            found = await self.repo.get_plan(ctx, plan_id)
            if found is None:
                return None
            doc, etag = found
            result = change(doc)
            if hasattr(result, "__await__"):
                result = await result  # type: ignore[misc]
            if not result:
                return doc, etag
            self.refresh_schedule(doc)
            doc["updatedAt"] = iso()
            try:
                return doc, await self.repo.replace_plan(ctx, doc, etag)
            except PreconditionFailed:
                continue
        logger.warning("planner write gave up after retries (plan %s)", plan_id)
        return None

    def item(self, doc: dict[str, Any], item_id: str) -> dict[str, Any]:
        for item in doc.get("items", []):
            if item["itemId"] == item_id:
                return item
        raise JrError("PLAN_ITEM_NOT_FOUND")

    # Scheduling -------------------------------------------------------------------------------

    def item_due_at(self, item: dict[str, Any], tz: str) -> datetime | None:
        """Earliest time the dispatcher should look at an item, None when never."""
        state = item.get("state")
        if state == "admitting":
            return self.now()
        if state not in SCHEDULABLE:
            return None
        if state == "waiting_credits" or item.get("startMode") == "now":
            return self.now()
        start = date.fromisoformat(item["window"]["start"])
        return max(self.now(), self.local_midnight(start, tz))

    def refresh_schedule(self, doc: dict[str, Any]) -> None:
        """Recompute `nextDueAt` and the `completed` plan state (data-model section 5)."""
        tz = doc.get("timeZone") or "Asia/Jakarta"
        if doc.get("state") != "active":
            doc["nextDueAt"] = None
            return
        due = [d for d in (self.item_due_at(i, tz) for i in doc.get("items", [])) if d is not None]
        doc["nextDueAt"] = iso_at(min(due)) if due else None
        today = self.today(tz)
        if all(self.item_terminal(i, today) for i in doc.get("items", [])):
            doc["state"] = "completed"
            doc["nextDueAt"] = None

    @staticmethod
    def item_terminal(item: dict[str, Any], today: date) -> bool:
        state = item.get("state")
        if state in ("approved", "cancelled"):
            return True
        past = date.fromisoformat(item["occurrenceDate"]) < today
        return past and state in ("missed", "needs_attention", "ready", "changes_requested")

    def window_for(self, occ: occurrences.Occurrence, today: date) -> dict[str, str]:
        assert occ.lead_start is not None and occ.latest_start is not None
        start = max(occ.lead_start, today)
        # Late moments (past the latest start, date still ahead) keep a same-day window.
        latest = (
            max(occ.latest_start, today) if occ.date and occ.date >= today else occ.latest_start
        )
        if start > latest:
            start = latest
        return {"start": start.isoformat(), "latestStart": latest.isoformat()}

    @staticmethod
    def unstarted(item: dict[str, Any]) -> bool:
        return item.get("state") in UNSTARTED_STATES

    def add_notice(self, doc: dict[str, Any], code: str, item_id: str | None = None) -> None:
        notice: dict[str, Any] = {"code": code, "at": iso()}
        if item_id:
            notice["itemId"] = item_id
        doc.setdefault("notices", []).append(notice)
        doc["notices"] = doc["notices"][-20:]

    def days_between(self, a: date, b: date) -> int:
        return (b - a) // timedelta(days=1)
