"""Guardian executor (T036, T051, T053, FR-043 to FR-047).

Calls the Guardian gate hook (default `not_evaluated` until 007) with stage `in_loop`, stores the
verdict on the candidate, emits `guardian.finding` per finding and `guardian.verdict` with the
route, and sends a `Verdict` message. The workflow's mutually exclusive loop edges route it:
`needs_refine` (a `regenerate` finding with loops left, consuming one loop, `loop.iteration`) to the
Art Director with the findings and fields to change; `finished` otherwise to the Copywriter.
Post-only findings are queued for the Composer hook (no loop). Exhaustion returns the best
candidate (highest score, earliest on ties, unscored last) with outcome `needs_review`;
`not_evaluated` never counts as a pass.
"""

from __future__ import annotations

import logging

from agent_framework import Executor, WorkflowContext, handler
from pydantic import ValidationError

from app.campaign import hooks
from app.campaign.events import CampaignEmitter, ProgressEvent
from app.campaign.executors.common import guard, out, put_candidate, step
from app.campaign.executors.state import CampaignState, FinalReady, Verdict, needs_refine
from app.campaign.hooks.guardian import not_evaluated
from app.campaign.models import GuardianVerdict

logger = logging.getLogger(__name__)


def best_candidate(state: CampaignState) -> str | None:
    """Highest score, earliest on ties, unscored last (FR-046)."""
    if not state.evaluated:
        return state.current_id
    order = {cid: i for i, (cid, _) in enumerate(state.evaluated)}
    scores: dict[str, int | None] = dict(state.evaluated)
    return min(
        scores,
        key=lambda cid: (scores[cid] is None, -(scores[cid] or 0), order[cid]),
    )


def post_only(verdict: GuardianVerdict) -> bool:
    """FR-037: a `refine` the final gate can still turn into a pass. Anything the final gate does
    not look at again keeps the run at `needs_review`: a finding that needs review, a gate left
    `not_evaluated`, or an open finding routed `regenerate` or `none` above INFO."""
    if any(f.needsReview for f in verdict.findings):
        return False
    if any(g.result == "not_evaluated" for g in verdict.hardGates or []):
        return False
    return all(f.fix in ("post", "rewrite") or f.severity == "INFO" for f in verdict.findings)


def route_for(verdict: GuardianVerdict, msg: Verdict) -> str:
    if needs_refine(msg):
        return "art_director"
    if verdict.verdict == "pass":
        return "copywriter"
    if msg.regenerate:
        return "best_candidate"
    if any(f.fix == "post" for f in verdict.findings):
        return "copywriter_post"
    return "copywriter"


async def phase_steps(
    wctx: WorkflowContext,
    state: CampaignState,
    agent: str,
    verdict: GuardianVerdict,
    loop: int | None = None,
) -> None:
    """Timeline narration of the 007 Guardian phases (agent.step with `phase`)."""
    for info in verdict.phases or []:
        status = "completed" if info.status == "done" else "skipped"
        if info.status == "failed":
            status = "failed"
        await step(
            wctx,
            state,
            agent,
            status,
            loop=loop,
            phase=info.phase,
            duration_ms=info.durationMs,
            reason_code=None if info.status == "done" else info.status,
        )


async def evaluate(state: CampaignState, wctx: WorkflowContext, msg: FinalReady) -> Verdict:
    loop = msg.loop
    candidate = state.candidates.get(msg.candidate_id or "")
    if msg.skip or candidate is None:
        # Refine produced nothing new: stop looping and return the best candidate so far.
        state.chosen_id = best_candidate(state)
        state.outcome_hint = "needs_review"
        await step(wctx, state, "guardian", "skipped", loop=loop, reason_code="no_candidate")
        return Verdict(candidate_id=state.chosen_id, loop=loop, cap=msg.cap, regenerate=False)
    await step(wctx, state, "guardian", "started", loop=loop)
    try:
        raw = await hooks.get("guardian").evaluate(
            state.ctx, candidate, state.structured_brief, state.brand, "in_loop", loop
        )
        verdict = GuardianVerdict.model_validate(
            raw.model_dump(by_alias=True) if hasattr(raw, "model_dump") else raw
        )
    except ValidationError:
        logger.warning("invalid guardian verdict for run %s", state.run_id)
        verdict = not_evaluated()
    candidate.verdicts.append(verdict)
    await put_candidate(state, candidate)
    state.verdict = verdict
    if verdict.verdict != "not_evaluated":
        state.evaluated.append((candidate.id, verdict.score))
    regenerate = verdict.verdict in ("refine", "fail") and any(
        f.fix == "regenerate" for f in verdict.findings
    )
    routed = Verdict(candidate_id=candidate.id, loop=loop, cap=msg.cap, regenerate=regenerate)
    route = route_for(verdict, routed)
    await phase_steps(wctx, state, "guardian", verdict, loop=loop)
    for finding in verdict.findings:
        await out(
            wctx, state, CampaignEmitter.finding_event(candidate.id, "in_loop", loop, finding)
        )
    await out(
        wctx, state, CampaignEmitter.verdict_event(candidate.id, "in_loop", loop, verdict, route)
    )
    if route == "art_director":
        state.refine_findings = [f for f in verdict.findings if f.fix == "regenerate"]
        state.post_fixes.extend(f for f in verdict.findings if f.fix == "post")
        state.loops_used = loop + 1
        state.campaign["loopsUsed"] = state.loops_used
        await out(
            wctx,
            state,
            CampaignEmitter.loop_iteration_event(
                loop + 1,
                msg.cap,
                "guardian_regenerate",
                [f.ruleId for f in state.refine_findings],
            ),
        )
    else:
        if route == "best_candidate":
            state.chosen_id = best_candidate(state)
            state.outcome_hint = "needs_review"
        else:
            state.chosen_id = candidate.id
            if verdict.verdict == "pass":
                state.outcome_hint = "passed"
            elif verdict.verdict == "refine" and post_only(verdict):
                state.outcome_hint = "refine_post"
            else:
                state.outcome_hint = "needs_review"
        # FR-036: every post finding reaches the Composer, on every route to the Copywriter.
        state.post_fixes.extend(f for f in verdict.findings if f.fix == "post")
    await step(
        wctx,
        state,
        "guardian",
        "completed",
        params={"verdict": verdict.verdict, "findings": len(verdict.findings)},
        loop=loop,
    )
    return routed


class GuardianExecutor(Executor):
    def __init__(self, state: CampaignState) -> None:
        super().__init__(id="guardian")
        self.state = state

    @handler
    async def run(self, msg: FinalReady, ctx: WorkflowContext[Verdict, ProgressEvent]) -> None:
        state = self.state
        routed = await guard(state, "guardian", evaluate(state, ctx, msg), jagarupa__loop=msg.loop)
        if state.stopped() or routed is None:
            return
        if not needs_refine(routed):
            chosen = state.candidates.get(state.chosen_id or "")
            if chosen is not None and chosen.status not in ("blocked",):
                chosen.status = "best"
                await put_candidate(state, chosen)
        await ctx.send_message(routed)
