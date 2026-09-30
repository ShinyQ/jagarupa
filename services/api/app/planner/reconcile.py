"""Item state reconciliation (feature 014, research R11, T046).

- `on_run_terminal`: 001 run terminal callback. Updates the linked item: `ready` when the run saved
  a result awaiting approval, one retry for restart and transient 005 failures, `needs_attention`
  for safety or content refusals and second failures, `cancelled` for cancellations. Credits of
  the attempt are read from the ledger (settled and refunded, FR-031).
- `refresh_approvals`: approval states (`approved`, `changes_requested`) from the approvals port
  (006 result until 010 registers its approval requests).
- `reconcile_plan`: tick repair: missed windows and calendar version drift (FR-006).
"""

from __future__ import annotations

import logging
from datetime import date
from typing import TYPE_CHECKING, Any

from app.core.ids import iso
from app.planner import notify, occurrences, ports
from app.planner.models import FINISHED_STATES, STARTED_STATES
from app.tenancy.context import TenantContext

if TYPE_CHECKING:
    from app.planner.core import PlannerCore
    from app.runs.models import Run

logger = logging.getLogger(__name__)

SAFETY_CODES = frozenset(
    {
        "INPUT_BLOCKED",
        "IMAGE_SAFETY_BLOCKED",
        "IMAGE_SAFETY_UNAVAILABLE",
        "SAFETY_BLOCKED",
        "CONTENT_FILTERED",
        "CLAIM_BLOCKED",
    }
)


def plan_link(run: Run) -> dict[str, Any] | None:
    campaign = getattr(run, "campaign", None) or {}
    link = campaign.get("plan")
    return link if isinstance(link, dict) and link.get("planId") else None


async def attempt_credits(core: PlannerCore, ctx: TenantContext, run_id: str) -> dict[str, int]:
    """Settled and refunded credits of one run from the ledger entries."""
    entries = await core.runs.ledger.run_entries(ctx, run_id)
    total = {"reserve": 0, "settle": 0, "refund": 0}
    for entry in entries:
        kind = entry.get("entryType")
        if kind in total:
            total[kind] += int(entry.get("amount", 0))
    # A settle releases the rest of the reservation (006 FR-064); a refund returns it all.
    refunded = total["refund"] + (
        max(0, total["reserve"] - total["settle"]) if total["settle"] else 0
    )
    return {"settled": total["settle"], "refunded": refunded}


def terminal_idr(core: PlannerCore, run_id: str) -> int:
    terminal = core.runs.events.terminal(run_id) or {}
    result = (terminal.get("data") or {}).get("result") or {}
    return int(((result.get("cost") or {}).get("idr")) or 0)


async def on_run_terminal(core: PlannerCore, ctx: TenantContext, run: Run) -> None:
    link = plan_link(run)
    if link is None or run.kind != "campaign":
        return
    plan_id, item_id = link["planId"], link["itemId"]
    credits = await attempt_credits(core, ctx, run.id)
    idr = terminal_idr(core, run.id)
    approval_id, approval = (None, None)
    if run.state == "succeeded":
        approval_id, approval = await ports.get("approvals").state(ctx, run.id)
    code = (run.outcome.code if run.outcome else None) or ""
    retryable = set(core.config.dispatch.retryable_reasons)
    attention_items: list[dict[str, Any]] = []

    def change(doc: dict[str, Any]) -> bool:
        attention_items.clear()
        item = next((i for i in doc.get("items", []) if i["itemId"] == item_id), None)
        if item is None:
            return False
        attempts = item.setdefault("attempts", [])
        entry = next((a for a in attempts if a.get("runId") == run.id), None)
        if entry is None:
            entry = {
                "attempt": int(link.get("attempt") or len(attempts) + 1),
                "runId": run.id,
                "origin": link.get("origin", "plan"),
                "admittedAt": run.createdAt or iso(),
            }
            attempts.append(entry)
        if entry.get("outcome") is not None:
            return False
        outcome = {"succeeded": "succeeded", "cancelled": "cancelled"}.get(run.state, "failed")
        entry["outcome"] = outcome
        reason = code or (run.outcome.reason if run.outcome else None)
        entry["reasonCode"] = str(reason)[:60] if reason else None
        totals = item.setdefault("credits", {"settled": 0, "refunded": 0, "idr": 0})
        totals["settled"] = int(totals.get("settled", 0)) + credits["settled"]
        totals["refunded"] = int(totals.get("refunded", 0)) + credits["refunded"]
        totals["idr"] = int(totals.get("idr", 0)) + idr
        highest = max((int(a.get("attempt", 0)) for a in attempts), default=0)
        current = (
            item.get("latestRunId") in (None, run.id)
            or item.get("state") == "admitting"
            or int(entry.get("attempt", 0)) >= highest
        )
        if not current:
            # An older attempt ended after a newer one started: keep the newer state.
            return True
        item["latestRunId"] = run.id
        if doc.get("state") == "cancelled" or item.get("state") == "cancelled":
            item["state"] = "cancelled"
            return True
        if run.state == "succeeded" and approval is not None:
            item["state"] = {"approved": "approved", "changes_requested": "changes_requested"}.get(
                approval, "ready"
            )
            if approval_id:
                item["approvalId"] = approval_id
            item.pop("attention", None)
            doc["seriesCheckStale"] = True
        elif run.state == "cancelled":
            item["state"] = "cancelled"
        elif (
            code in retryable and int(item.get("retriesUsed", 0)) < core.config.dispatch.max_retries
        ):
            item["retriesUsed"] = int(item.get("retriesUsed", 0)) + 1
            item["state"] = "scheduled"
            item["startMode"] = "now"
        else:
            safety = code in SAFETY_CODES or run.state == "blocked"
            item["state"] = "needs_attention"
            item["attention"] = {"code": "SAFETY_BLOCKED" if safety else "RUN_FAILED"}
            attention_items.append(item)
        return True

    saved = await core.mutate(ctx, plan_id, change)
    if saved is not None:
        for item in attention_items:
            await notify.item_attention(core, ctx, saved[0], item)
    core.kick()


async def refresh_approvals(core: PlannerCore, ctx: TenantContext, doc: dict[str, Any]) -> bool:
    """Update finished items from the approvals port in place; True when anything changed."""
    changed = False
    port = ports.get("approvals")
    for item in doc.get("items", []):
        if item.get("state") not in ("ready", "changes_requested") or not item.get("latestRunId"):
            continue
        approval_id, state = await port.state(ctx, item["latestRunId"])
        target = {"approved": "approved", "changes_requested": "changes_requested"}.get(
            state or "", item["state"]
        )
        if target != item["state"] or (approval_id and approval_id != item.get("approvalId")):
            item["state"] = target
            if approval_id:
                item["approvalId"] = approval_id
            changed = True
    return changed


def copy_approvals(source: dict[str, Any], fresh: dict[str, Any]) -> bool:
    by_id = {i["itemId"]: i for i in source.get("items", [])}
    changed = False
    for item in fresh.get("items", []):
        src = by_id.get(item["itemId"])
        if src is None or src.get("latestRunId") != item.get("latestRunId"):
            continue
        if item.get("state") in FINISHED_STATES and src.get("state") in FINISHED_STATES:
            if (item["state"], item.get("approvalId")) != (src["state"], src.get("approvalId")):
                item["state"] = src["state"]
                if src.get("approvalId"):
                    item["approvalId"] = src["approvalId"]
                changed = True
    return changed


def mark_missed(core: PlannerCore, doc: dict[str, Any], today: date) -> list[dict[str, Any]]:
    """Items whose latest start passed without admission become `missed` (FR-026)."""
    missed = []
    for item in doc.get("items", []):
        if item.get("state") not in ("scheduled", "waiting_credits"):
            continue
        if date.fromisoformat(item["window"]["latestStart"]) < today:
            item["state"] = "missed"
            item["attention"] = {"code": "WINDOW_MISSED"}
            missed.append(item)
    return missed


def apply_calendar_drift(core: PlannerCore, doc: dict[str, Any], today: date) -> bool:
    """Re-resolve unstarted calendar items when the calendar version changed (FR-006)."""
    version = core.calendar.version
    if doc.get("calendarVersion") == version:
        return False
    for item in doc.get("items", []):
        moment_id = item.get("momentId")
        if not moment_id or not core.unstarted(item):
            continue
        moment = core.calendar.get(moment_id)
        if moment is None:
            item["state"] = "needs_attention" if item["state"] != "draft" else "draft"
            item["attention"] = {"code": "MOMENT_REMOVED"}
            core.add_notice(doc, "MOMENT_REMOVED", item["itemId"])
            continue
        if moment.rule != "configured":
            continue
        year = int(item["occurrenceDate"][:4])
        occ = occurrences.re_resolve(core.calendar, moment_id, year, core.buffer_days)
        if occ is None or occ.date is None:
            item["state"] = "needs_attention" if item["state"] != "draft" else "draft"
            item["attention"] = {"code": "MOMENT_REMOVED"}
            core.add_notice(doc, "MOMENT_REMOVED", item["itemId"])
            continue
        if occ.occurrence_id != item["occurrenceId"] or occ.date_status != item.get("dateStatus"):
            item["occurrenceId"] = occ.occurrence_id
            item["occurrenceDate"] = occ.date.isoformat()
            item["dateStatus"] = occ.date_status
            item["window"] = core.window_for(occ, today)
            core.add_notice(doc, "MOMENT_DATE_UPDATED", item["itemId"])
    doc["calendarVersion"] = version
    return True


async def reconcile_plan(
    core: PlannerCore, ctx: TenantContext, plan_id: str
) -> list[dict[str, Any]]:
    """Tick repair of one active plan; returns items that newly need attention."""
    newly: list[dict[str, Any]] = []

    async def change(doc: dict[str, Any]) -> bool:
        newly.clear()
        if doc.get("state") != "active":
            return False
        today = core.today(doc.get("timeZone") or "Asia/Jakarta")
        changed = apply_calendar_drift(core, doc, today)
        missed = mark_missed(core, doc, today)
        newly.extend(missed)
        approvals = await refresh_approvals(core, ctx, doc)
        changed = changed or bool(missed) or approvals
        before = (doc.get("state"), doc.get("nextDueAt"))
        core.refresh_schedule(doc)
        return changed or before != (doc.get("state"), doc.get("nextDueAt"))

    saved = await core.mutate(ctx, plan_id, change)
    if saved is not None:
        for item in newly:
            await notify.item_attention(core, ctx, saved[0], item)
    return newly


def started(item: dict[str, Any]) -> bool:
    return item.get("state") in STARTED_STATES


# Revision linkage (FR-039, T058) -----------------------------------------------------------


async def resolve_revision(core: PlannerCore, ctx: TenantContext, brief: Any) -> dict | None:
    """Plan link for a Studio revision of a plan item's run (`revisionOf`, added by 010): the
    source run must be the context tenant's and carry `campaign.plan`; origin `revision`."""
    source = getattr(brief, "revisionOf", None) or getattr(brief, "revisionOfRunId", None)
    if not isinstance(source, str) or not source.startswith("r-"):
        return None
    run = await core.runs.runs.get(ctx, source)
    if run is None or run.tenantId != ctx.tenant_id:
        return None
    link = plan_link(run)
    if link is None:
        return None
    found = await core.repo.get_plan(ctx, link["planId"])
    if found is None:
        return None
    item = next((i for i in found[0].get("items", []) if i["itemId"] == link["itemId"]), None)
    if item is None:
        return None
    return {
        "planId": link["planId"],
        "itemId": link["itemId"],
        "attempt": len(item.get("attempts") or []) + 1,
        "origin": "revision",
        "calendarVersion": found[0].get("calendarVersion"),
    }


async def record_revision(
    core: PlannerCore, ctx: TenantContext, link: dict[str, Any], run_id: str
) -> None:
    """The admitted revision run becomes the item's latest attempt (state `queued`)."""

    def change(doc: dict[str, Any]) -> bool:
        item = next((i for i in doc.get("items", []) if i["itemId"] == link["itemId"]), None)
        if item is None or any(a.get("runId") == run_id for a in item.get("attempts") or []):
            return False
        item.setdefault("attempts", []).append(
            {
                "attempt": int(link.get("attempt") or len(item["attempts"]) + 1),
                "runId": run_id,
                "origin": "revision",
                "admittedAt": iso(),
            }
        )
        item["attempts"] = item["attempts"][-20:]
        item["latestRunId"] = run_id
        item["state"] = "queued"
        item.pop("approvalId", None)
        item.pop("attention", None)
        return True

    await core.mutate(ctx, link["planId"], change)
