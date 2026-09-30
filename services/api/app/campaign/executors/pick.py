"""Pick executor (T034, FR-039 to FR-041).

After the draft stage: `pick.requested` with the candidate ids and expiry, then wait on the
in-process pick gate for up to the profile's pick timeout (10 minutes). While waiting the run
releases its fair-queue slot and re-enters the queue on resume; the wait does not count toward the
active-time deadline. The pick endpoint resolves the gate once (`PICK_NOT_AWAITED` otherwise).
Without a pick at expiry the brand-default-preset candidate (lowest index) is taken and recorded
as automatic. With one candidate the step is skipped.
"""

from __future__ import annotations

import asyncio
from datetime import timedelta

from agent_framework import Executor, WorkflowContext, handler

from app.campaign.events import CampaignEmitter, ProgressEvent
from app.campaign.executors.common import guard, out, put_candidate, step
from app.campaign.executors.state import CampaignState, CompositesDone, Picked
from app.campaign.models import Candidate
from app.core.ids import iso, utcnow
from app.queue.fair_queue import Ticket

REQUEUE_LIMIT = 1000


def auto_choice(state: CampaignState, candidate_ids: list[str]) -> str:
    """Brand default preset candidate with the lowest index, else the lowest index (FR-041)."""
    default = state.brand.default_preset if state.brand else None
    candidates = [state.candidates[c] for c in candidate_ids]
    candidates.sort(key=lambda c: c.index)
    for candidate in candidates:
        preset = candidate.shotSpec.presetId if candidate.shotSpec else None
        if preset == default:
            return candidate.id
    return candidates[0].id


def capacity_callbacks(state: CampaignState):
    """Release the fair-queue slot while waiting and re-enter the queue on resume (R2)."""
    runs = state.deps.runs
    active = runs.registry.get(state.ctx.tenant_id, state.run_id)
    if active is None:
        return None, None

    async def release() -> None:
        runs.queue.release(active.ticket)

    async def reacquire() -> None:
        old = active.ticket
        ticket = Ticket(
            run_id=state.run_id,
            tenant_id=state.ctx.tenant_id,
            weight=old.weight,
            max_active=old.max_active,
        )
        active.ticket = ticket
        runs.queue.enqueue(ticket, REQUEUE_LIMIT)
        while not ticket.granted.is_set() and not state.stopped():
            ticket.changed.clear()
            if ticket.granted.is_set():
                break
            try:
                await asyncio.wait_for(ticket.changed.wait(), timeout=0.5)
            except TimeoutError:
                continue

    return release, reacquire


async def refreshed(state: CampaignState, candidate_id: str) -> Candidate:
    """Reload a candidate so fields written by the pick endpoint (chips) are kept."""
    candidate = state.candidates[candidate_id]
    doc = await state.deps.repo.get_doc(state.ctx, candidate_id, "campaign_candidate")
    if doc is not None:
        candidate.chips = list(doc.get("chips") or candidate.chips)
    return candidate


async def run_pick(state: CampaignState, wctx: WorkflowContext) -> None:
    drafts = [c for c in state.drafts if state.candidates[c].status == "ready"]
    if len(drafts) == 1:
        state.picked_id = drafts[0]
        state.auto_pick = None
        state.campaign["pick"] = {"state": "skipped", "candidateId": drafts[0]}
        await step(wctx, state, "pick", "skipped", params={"count": 1})
    else:
        await wait_for_pick(state, wctx, drafts)
    if state.picked_id is None:
        return
    for candidate_id in state.drafts:
        candidate = await refreshed(state, candidate_id)
        if candidate.status != "ready":
            continue
        candidate.status = "picked" if candidate_id == state.picked_id else "discarded"
        await put_candidate(state, candidate)
    state.current_id = state.picked_id
    await state.save_run()


async def wait_for_pick(state: CampaignState, wctx: WorkflowContext, drafts: list[str]) -> None:
    deps = state.deps
    timeout = float(state.profile.pick_timeout_s)
    expires = iso(utcnow() + timedelta(seconds=timeout))
    gate = deps.pick_gates.open(state.ctx.tenant_id, state.run_id, drafts, expires)
    requested = iso()
    state.campaign["pick"] = {"state": "awaiting", "requestedAt": requested, "expiresAt": expires}
    await state.save_run()
    await step(wctx, state, "pick", "started", params={"count": len(drafts)})
    await out(wctx, state, CampaignEmitter.progress_event("awaiting_pick"))
    n = len(drafts) if len(drafts) in (1, 2, 4) else state.n
    reason = state.n_reason if len(drafts) == state.n else "safety_discarded"
    await out(
        wctx, state, CampaignEmitter.pick_requested_event(drafts, n, expires, n_reason=reason)
    )
    release, reacquire = capacity_callbacks(state)
    state.pause_since = deps.clock()
    try:
        outcome = await gate.wait(timeout, release=release, reacquire=reacquire)
    finally:
        state.paused_s += deps.clock() - state.pause_since
        state.pause_since = None
        deps.pick_gates.close(state.run_id)
    if outcome.cancelled or state.stopped():
        state.stop = state.stop or "cancelled"
        return
    if outcome.candidate_id is None:
        state.picked_id = auto_choice(state, drafts)
        state.auto_pick = True
        by = None
    else:
        state.picked_id = outcome.candidate_id
        state.auto_pick = False
        by = outcome.by
    # Chips sent with the pick are stored by the pick endpoint (candidate docs and preset
    # preferences) with the `campaign.pick` audit; the run only reports them.
    chips = [c for c in outcome.chips if c.get("candidateId") in drafts]
    state.campaign["pick"] = {
        "state": "auto" if state.auto_pick else "received",
        "candidateId": state.picked_id,
        "requestedAt": requested,
        "expiresAt": expires,
        "by": by,
        "auto": bool(state.auto_pick),
    }
    await out(
        wctx,
        state,
        CampaignEmitter.pick_received_event(state.picked_id, bool(state.auto_pick), chips),
    )
    await step(wctx, state, "pick", "completed", params={"auto": bool(state.auto_pick)})


class PickExecutor(Executor):
    def __init__(self, state: CampaignState) -> None:
        super().__init__(id="pick")
        self.state = state

    @handler
    async def run(self, msg: CompositesDone, ctx: WorkflowContext[Picked, ProgressEvent]) -> None:
        state = self.state
        await guard(state, "pick", run_pick(state, ctx))
        if not state.stopped() and state.picked_id is not None:
            await ctx.send_message(Picked(candidate_id=state.picked_id))
