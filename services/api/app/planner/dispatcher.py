"""PlanDispatcher: background admission of due plan items (feature 014, research R5, T045).

One asyncio task in the api lifespan (single replica). Each tick:
1. count plan items in flight platform wide (runs this dispatcher admitted that are still in the
   001 run registry) and stop at `PLANNER_GLOBAL_MAX_INFLIGHT` (default 1);
2. for each active plan with `nextDueAt <= now` (earliest first): skip tenants with any queued or
   running run (interactive runs keep priority, 001 per-tenant limits unchanged); mark missed
   windows; take the first eligible item in dispatch order; re-resolve the plan owner's
   membership (suspended or removed stops the item); re-price the item and refuse with
   `PLAN_ESTIMATE_CHANGED` when it rose above the confirmed estimate; claim it with the plan etag
   (idempotent under double ticks); admit it through the normal 006 admission
   (`CampaignKind.start_linked`: G1, pre-check, credit reservation, fair queue) on behalf of the
   owner; map the result to `queued`, `waiting_credits` or `needs_attention`.
The run terminal callback requests an extra tick so the next item starts without waiting (FR-027).
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
from datetime import date, timedelta
from typing import TYPE_CHECKING, Any

from app.campaign import admission, options
from app.campaign.models import CampaignBrief
from app.campaign.profile import resolve_profile
from app.core.errors import JrError
from app.core.ids import iso, ulid
from app.core.telemetry import span
from app.db.errors import PreconditionFailed
from app.planner import estimate, notify, reconcile
from app.planner.core import SCHEDULABLE, iso_at
from app.runs.kinds.base import get_kind
from app.tenancy.context import TenantContext

if TYPE_CHECKING:
    from app.planner.core import PlannerCore
    from app.planner.reminders import ReminderJob

logger = logging.getLogger(__name__)

RECONCILE_EVERY_TICKS = 5
TRANSIENT_CODES = frozenset(
    {"QUEUE_FULL", "G1_UNAVAILABLE", "ESTIMATE_UNAVAILABLE", "INTERNAL_ERROR"}
)
ATTENTION_FOR_CODE = {
    "INPUT_BLOCKED": "G1_BLOCKED",
    "CLAIM_BLOCKED": "RULES_BLOCKER",
    "CLAIM_CONFIRMATION_REQUIRED": "RULES_MAJOR_UNCONFIRMED",
    "PRODUCT_NOT_READY": "PRODUCT_NOT_READY",
    "PRODUCT_NOT_ALLOWED": "PRODUCT_NOT_READY",
    "NOT_FOUND": "PRODUCT_NOT_READY",
    "BRAND_KIT_NONE": "BRAND_KIT_NONE",
    "ENGINE_NOT_ALLOWED": "IMAGE_ENGINE_UNAVAILABLE",
    "ENGINE_UNAVAILABLE": "IMAGE_ENGINE_UNAVAILABLE",
    "TENANT_FORBIDDEN": "TENANT_SUSPENDED",
    "ROLE_FORBIDDEN": "TENANT_SUSPENDED",
}


class PlanDispatcher:
    def __init__(self, core: PlannerCore, reminders: ReminderJob | None = None) -> None:
        self.core = core
        self.reminders = reminders
        self._lock = asyncio.Lock()
        self._wake = asyncio.Event()
        self._task: asyncio.Task[None] | None = None
        self._inflight: set[str] = set()
        self._ticks = 0
        core.kick = self.kick

    # Lifecycle ------------------------------------------------------------------------------

    def kick(self) -> None:
        self._wake.set()

    def start(self) -> None:
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._loop(), name="planner-dispatcher")

    async def stop(self) -> None:
        task, self._task = self._task, None
        if task is not None:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError, Exception):
                await task

    async def _loop(self) -> None:
        while True:
            try:
                await self.tick()
            except asyncio.CancelledError:
                raise
            except Exception:  # noqa: BLE001 - the loop survives any tick failure
                logger.exception("planner dispatcher tick failed")
            self._wake.clear()
            with contextlib.suppress(TimeoutError):
                await asyncio.wait_for(self._wake.wait(), timeout=self.core.tick_seconds)

    # Tick -----------------------------------------------------------------------------------

    def inflight(self) -> int:
        active = {r.run_id for r in self.core.runs.registry.active()}
        self._inflight &= active
        return len(self._inflight)

    def busy_tenants(self) -> set[str]:
        return {r.tenant_id for r in self.core.runs.registry.active()}

    async def tick(self) -> int:
        """One dispatch cycle; returns the number of items admitted."""
        async with self._lock:
            self._ticks += 1
            admitted = 0
            with span("jr.planner.dispatch") as current:
                if self._ticks % RECONCILE_EVERY_TICKS == 1:
                    await self.reconcile_all()
                now_iso = iso_at(self.core.now())
                for tenant_id, plan_id in await self.core.repo.system_due_plans(now_iso):
                    if self.inflight() >= self.core.global_max_inflight:
                        break
                    if tenant_id in self.busy_tenants():
                        continue
                    try:
                        if await self.dispatch_plan(tenant_id, plan_id):
                            admitted += 1
                    except Exception:  # noqa: BLE001 - one plan never blocks the others
                        logger.exception("planner dispatch failed for plan %s", plan_id)
                current.set_attribute("jagarupa.items", admitted)
            if self.reminders is not None:
                try:
                    await self.reminders.run()
                except Exception:  # noqa: BLE001
                    logger.exception("planner reminders failed")
            return admitted

    async def reconcile_all(self) -> None:
        for tenant_id, plan_id in await self.core.repo.system_active_plans():
            ctx = await self.system_ctx(tenant_id)
            if ctx is None:
                continue
            try:
                await reconcile.reconcile_plan(self.core, ctx, plan_id)
            except Exception:  # noqa: BLE001
                logger.exception("planner reconcile failed for plan %s", plan_id)

    async def system_ctx(self, tenant_id: str) -> TenantContext | None:
        tenant = await self.core.tenants.system_get_tenant(tenant_id)
        return TenantContext.system_for(tenant) if tenant is not None else None

    async def owner_ctx(self, tenant_id: str, user_id: str | None) -> TenantContext | None:
        """The plan owner's context, re-resolved like a request (FR-047): active membership in
        an active tenant, else None."""
        if not user_id:
            return None
        tenant = await self.core.tenants.system_get_tenant(tenant_id)
        if tenant is None or tenant.status == "suspended":
            return None
        membership = await self.core.tenants.system_get_membership(tenant_id, user_id)
        if membership is None or membership.status != "active":
            return None
        return TenantContext.for_member(
            tenant, user_id, list(membership.roles), bool(tenant.demo), f"planner-{ulid()}"
        )

    # One plan ---------------------------------------------------------------------------------

    def _eligible(self, doc: dict[str, Any], today: date) -> list[dict[str, Any]]:
        out = []
        for item in estimate.dispatch_order(doc.get("items", [])):
            if item.get("state") not in SCHEDULABLE:
                continue
            start = date.fromisoformat(item["window"]["start"])
            if (
                item.get("startMode") == "now"
                or item["state"] == "waiting_credits"
                or today >= start
            ):
                out.append(item)
        return out

    def _release_stale(self, doc: dict[str, Any]) -> bool:
        stale = timedelta(
            seconds=self.core.tick_seconds * self.core.config.dispatch.claim_stale_ticks
        )
        changed = False
        for item in doc.get("items", []):
            claim = item.get("claim") or {}
            if item.get("state") != "admitting" or not claim.get("at"):
                continue
            from datetime import datetime

            at = datetime.fromisoformat(claim["at"].replace("Z", "+00:00"))
            if self.core.now() - at > stale:
                item["state"] = "scheduled"
                item.pop("claim", None)
                changed = True
        return changed

    async def dispatch_plan(self, tenant_id: str, plan_id: str) -> bool:
        sys_ctx = await self.system_ctx(tenant_id)
        if sys_ctx is None:
            return False
        found = await self.core.repo.get_plan(sys_ctx, plan_id)
        if found is None:
            return False
        doc, etag = found
        if doc.get("state") != "active":
            return False
        today = self.core.today(doc.get("timeZone") or "Asia/Jakarta")
        changed = self._release_stale(doc)
        missed = reconcile.mark_missed(self.core, doc, today)
        changed = changed or bool(missed)
        eligible = self._eligible(doc, today)
        if not eligible:
            await self._write(sys_ctx, doc, etag, changed)
            for item in missed:
                await notify.item_attention(self.core, sys_ctx, doc, item)
            return False
        item = eligible[0]
        owner = await self.owner_ctx(tenant_id, doc.get("ownerUserId") or doc.get("confirmedBy"))
        if owner is None:
            self._attention(item, "TENANT_SUSPENDED")
            await self._write(sys_ctx, doc, etag, True)
            return False
        # US4-5: references no longer approved are dropped and a removed preset falls back
        # before admission (admission would refuse the whole item otherwise).
        if await self._refresh_look(owner, doc, item, brand_ctx=None):
            changed = True
        # FR-023: never start on a cost above what the owner confirmed.
        brand = await options.brand_or_none(owner)
        profile = admission.profile_for(resolve_profile(None), brand)
        priced = await estimate.item_quote(self.core, owner, item["brief"], profile)
        confirmed = (item.get("estimate") or {}).get("maxCredits")
        if priced.get("unavailableReason") == "IMAGE_ENGINE_UNAVAILABLE":
            self._attention(item, "IMAGE_ENGINE_UNAVAILABLE")
            await self._write(sys_ctx, doc, etag, True)
            await notify.item_attention(self.core, sys_ctx, doc, item)
            return False
        if "unavailableReason" in priced:
            await self._write(sys_ctx, doc, etag, changed)
            return False
        if confirmed is not None and priced["maxCredits"] > int(confirmed):
            self._attention(item, "PLAN_ESTIMATE_CHANGED")
            await self._write(sys_ctx, doc, etag, True)
            await notify.item_attention(self.core, sys_ctx, doc, item)
            return False
        # Claim with the plan etag: a concurrent tick or edit loses the race cleanly.
        token = ulid()
        attempt = len(item.get("attempts") or []) + 1
        item["state"] = "admitting"
        item["claim"] = {"token": token, "at": iso()}
        self.core.refresh_schedule(doc)
        doc["updatedAt"] = iso()
        try:
            await self.core.repo.replace_plan(sys_ctx, doc, etag)
        except PreconditionFailed:
            return False
        link = {
            "planId": plan_id,
            "itemId": item["itemId"],
            "attempt": attempt,
            "origin": item.get("nextOrigin") or "plan",
            "calendarVersion": doc.get("calendarVersion"),
        }
        with span("jr.planner.admit", tenant=tenant_id, plan=plan_id, demo=owner.demo) as current:
            run_id, code, details = None, None, {}
            try:
                brief = CampaignBrief.model_validate(item["brief"])
                accepted = await get_kind("campaign").start_linked(
                    self.core.runs, owner, brief, link
                )
                run_id = accepted.runId
                self._inflight.add(run_id)
            except JrError as exc:
                code, details = exc.code, exc.details
            except Exception:  # noqa: BLE001 - treated as transient, retried next tick
                logger.exception("planner admission failed for plan %s", plan_id)
                code = "INTERNAL_ERROR"
            if run_id:
                current.set_attribute("jagarupa.run", run_id)
            current.set_attribute("jagarupa.outcome", "queued" if run_id else (code or "failed"))
        attention: list[dict[str, Any]] = []
        stop: list[str] = []

        def apply(fresh: dict[str, Any]) -> bool:
            attention.clear()
            stop.clear()
            target = next(
                (i for i in fresh.get("items", []) if i["itemId"] == item["itemId"]), None
            )
            if target is None or (target.get("claim") or {}).get("token") != token:
                return False
            target.pop("claim", None)
            if fresh.get("state") != "active" or target.get("state") == "cancelled":
                # Cancelled (plan or item) while admitting: keep the cancellation and stop the
                # run that was just admitted (001 settlement refunds it).
                recorded = any(a.get("runId") == run_id for a in target.get("attempts") or [])
                if run_id:
                    stop.append(run_id)
                if run_id and not recorded:
                    target.setdefault("attempts", []).append(
                        {
                            "attempt": attempt,
                            "runId": run_id,
                            "origin": link["origin"],
                            "admittedAt": iso(),
                        }
                    )
                if run_id:
                    target["latestRunId"] = run_id
                return True
            if run_id and any(a.get("runId") == run_id for a in target.get("attempts") or []):
                # The run already ended and the terminal callback recorded it.
                target["latestRunId"] = run_id
                target.pop("nextOrigin", None)
            elif run_id:
                target["state"] = "queued"
                target["latestRunId"] = run_id
                target.pop("attention", None)
                target.pop("nextOrigin", None)
                target.setdefault("attempts", []).append(
                    {
                        "attempt": attempt,
                        "runId": run_id,
                        "origin": link["origin"],
                        "admittedAt": iso(),
                    }
                )
                target["attempts"] = target["attempts"][-20:]
            elif code == "INSUFFICIENT_CREDITS":
                if target.get("state") != "waiting_credits":
                    attention.append(target)
                target["state"] = "waiting_credits"
            elif code in TRANSIENT_CODES:
                target["state"] = "scheduled"
            else:
                self._attention(target, ATTENTION_FOR_CODE.get(code or "", "RUN_FAILED"), details)
                attention.append(target)
            return True

        saved = await self.core.mutate(sys_ctx, plan_id, apply)
        for cancelled in stop:
            with contextlib.suppress(JrError):
                await self.core.runs.cancel(owner, cancelled)
        if saved is not None:
            for target in attention:
                await notify.item_attention(self.core, sys_ctx, saved[0], target)
        return run_id is not None

    @staticmethod
    def _attention(item: dict[str, Any], code: str, details: dict[str, Any] | None = None) -> None:
        item["state"] = "needs_attention"
        attention: dict[str, Any] = {"code": code}
        findings = (details or {}).get("findings") or []
        rule = findings[0].get("ruleId") if findings else None
        rule = rule or ((details or {}).get("ruleIds") or [None])[0]
        if rule:
            attention["ruleId"] = rule
        hint = findings[0].get("messageKey") if findings else None
        if isinstance(hint, str) and hint:
            attention["fixHintKey"] = hint[:120]
        item["attention"] = attention

    async def _refresh_look(
        self, owner: TenantContext, doc: dict[str, Any], item: dict[str, Any], brand_ctx: Any
    ) -> bool:
        del brand_ctx
        from app.planner import briefs

        look = dict(doc.get("seriesLook") or {})
        try:
            checked, notices = await briefs.check_look(self.core, owner, look)
        except JrError:
            return False
        if not notices:
            return False
        doc["seriesLook"] = {k: v for k, v in checked.items() if k != "changedAt"}
        for other in doc.get("items", []):
            if self.core.unstarted(other):
                other["brief"] = briefs.apply_look(other["brief"], doc["seriesLook"])
        for code in notices:
            self.core.add_notice(doc, code, item["itemId"])
        return True

    async def _write(
        self, ctx: TenantContext, doc: dict[str, Any], etag: str, changed: bool
    ) -> None:
        before = doc.get("nextDueAt")
        self.core.refresh_schedule(doc)
        if not changed and before == doc.get("nextDueAt"):
            return
        doc["updatedAt"] = iso()
        with contextlib.suppress(PreconditionFailed):
            await self.core.repo.replace_plan(ctx, doc, etag)
