"""Run admission and execution (FR-038 to FR-040, FR-045, FR-049, FR-053, FR-062).

Admission order: tenant context (dependency), permission, G1 input gate, queue placement check,
credit reservation, run document (`queued`), `run.accepted`. The HTTP call returns 202 at once;
a background task waits for a fair-queue slot, runs the kind and ends with exactly one terminal
event after settling or refunding credits.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import datetime
from typing import Any

from app.core.config import Settings
from app.core.errors import JrError
from app.core.ids import iso, ulid
from app.core.telemetry import span
from app.credits.ledger import CreditLedger, Settlement
from app.credits.pricing import PlatformConfig
from app.guardrails.input_gate import GateInput, InputGate, run_gate
from app.queue.fair_queue import FairQueue, Ticket
from app.runs.events import EventStore
from app.runs.kinds.base import ExecutionContext, RunCancelled, RunFailed, Sleep, get_kind
from app.runs.models import (
    TERMINAL_EVENT_FOR_STATE,
    CreateRunRequest,
    Run,
    RunAccepted,
    RunCredits,
    RunOutcome,
)
from app.runs.registry import ActiveRun, RunRegistry
from app.runs.repository import RunRepository
from app.telemetry.metrics import record_run, record_safety_event
from app.telemetry.spans import current_trace_id, is_eval_tenant, set_canonical
from app.tenancy.audit import AuditWriter
from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)
# Backoff for ending a failed run while the store or token endpoint is down (about 4 minutes).
FINALIZE_RETRY_DELAYS_S = (2.0, 5.0, 15.0, 30.0, 60.0, 120.0)

TerminalCallback = Callable[[TenantContext, Run], Awaitable[None]]
_SUCCESS_OUTCOMES = frozenset({"passed", "needs_review", "partial"})


def _success_outcome(result: dict[str, Any] | None) -> str:
    outcome = (result or {}).get("outcome")
    return outcome if outcome in _SUCCESS_OUTCOMES else "ok"


def _record_run_metrics(ctx: TenantContext, run: Run, result: dict[str, Any] | None) -> None:
    """`jr_run_duration_ms` and `jr_run_outcomes_total` (016 FR-049); never fails the run."""
    try:
        started = datetime.fromisoformat(run.startedAt or run.createdAt)
        ended = datetime.fromisoformat(run.endedAt) if run.endedAt else started
        duration_ms = (ended - started).total_seconds() * 1000
        state = str(run.state)
        outcome = _success_outcome(result) if state == "succeeded" else state
        record_run(
            duration_ms,
            run_kind=run.kind,
            outcome="refused" if outcome == "blocked" else outcome,
            eval_traffic=is_eval_tenant(ctx.tenant_id),
        )
    except Exception:  # noqa: BLE001 - telemetry must never affect the run
        logger.debug("run metrics skipped for %s", run.id)


class RunService:
    def __init__(
        self,
        *,
        runs: RunRepository,
        events: EventStore,
        ledger: CreditLedger,
        queue: FairQueue,
        gate: InputGate,
        audit: AuditWriter,
        platform: PlatformConfig,
        settings: Settings,
        sleep: Sleep = asyncio.sleep,
    ) -> None:
        self.runs = runs
        self.events = events
        self.ledger = ledger
        self.queue = queue
        self.gate = gate
        self.audit = audit
        self.platform = platform
        self.settings = settings
        self.sleep = sleep
        self.registry = RunRegistry()
        # Feature 005 image engine layer; wired by `Services` after construction.
        self.images: Any = None
        # Called after every terminal write (014 planner reconciliation); errors are isolated.
        self._terminal_callbacks: list[TerminalCallback] = []

    def register_terminal_callback(self, callback: TerminalCallback) -> None:
        """Subscribe to run terminal states (after the terminal event and credit settlement)."""
        if callback not in self._terminal_callbacks:
            self._terminal_callbacks.append(callback)

    def unregister_terminal_callback(self, callback: TerminalCallback) -> None:
        if callback in self._terminal_callbacks:
            self._terminal_callbacks.remove(callback)

    async def _notify_terminal(self, ctx: TenantContext, run: Run) -> None:
        for callback in list(self._terminal_callbacks):
            try:
                await callback(ctx, run)
            except Exception:  # noqa: BLE001 - a subscriber never changes the run outcome
                logger.exception("terminal callback failed for run %s", run.id)

    # Admission -----------------------------------------------------------------------------

    async def admit(self, ctx: TenantContext, request: CreateRunRequest) -> RunAccepted:
        return await self.start(ctx, request.kind, request.input)

    async def start(
        self,
        ctx: TenantContext,
        kind_name: str,
        raw_input: Any,
        *,
        permission: str = "runs.start",
        run_id: str | None = None,
    ) -> RunAccepted:
        """Admit a run of any registered kind. Feature services (library ingest) call this with
        their own permission and may pre-allocate `run_id` to link records before execution."""
        with span("jr.run.admit", tenant=ctx.tenant_id, run_kind=kind_name) as current:
            ctx.require(permission)  # type: ignore[arg-type]
            kind = get_kind(kind_name)
            data = kind.validate_input(raw_input)
            before_admit = getattr(kind, "before_admit", None)
            if before_admit is not None:
                await before_admit(ctx, data)
            image_block, image_credits = None, 0
            needs_images = getattr(kind, "needs_images", None)
            produces = (
                needs_images(data)
                if needs_images is not None
                else getattr(kind, "produces_images", False)
            )
            if produces:
                # Engine resolution and image pricing before any reservation (FR-009).
                if self.images is None:
                    raise JrError(
                        "ENGINE_UNAVAILABLE", details={"engine": "", "availability": "not_deployed"}
                    )
                requested, allow_fallback, render_plan = kind.image_request(data)  # type: ignore[attr-defined]
                image_block, image_credits = self.images.admit(
                    ctx, requested, allow_fallback, render_plan
                )

            decision = await run_gate(
                self.gate,
                GateInput(
                    tenant_id=ctx.tenant_id,
                    user_id=ctx.user_id,
                    run_kind=kind.name,
                    text_fields=kind.gate_text(data),
                    locale=ctx.tenant.settings.locale,
                ),
                self.settings.g1_timeout_seconds,
            )
            if not decision.allow:
                set_canonical(
                    current,
                    outcome="refused",
                    reason_code=decision.reason_code,
                    safety__blocked=True,
                    safety__stage="G1",
                )
                record_safety_event(stage="G1", eval_traffic=is_eval_tenant(ctx.tenant_id))
                if decision.error:
                    raise JrError("G1_UNAVAILABLE")
                await self.audit.record(
                    ctx,
                    "g1.blocked",
                    target=f"run:{kind.name}",
                    after={
                        "reasonCode": decision.reason_code,
                        "gateVersion": decision.gate_version,
                        "field": getattr(decision, "field", None),
                    },
                )
                details = {"reasonCode": decision.reason_code, "stage": "G1"}
                if getattr(decision, "field", None):
                    details["field"] = decision.field
                raise JrError("INPUT_BLOCKED", details=details)

            plan = self.platform.plan(ctx.tenant.plan)
            estimate = kind.estimate_credits(data, self.platform) + image_credits
            run_id = run_id or f"r-{ulid()}"
            run_block = getattr(kind, "run_block", None)
            campaign_block = run_block(data) if run_block is not None else None
            max_active = plan.max_active_runs
            kind_cap = getattr(kind, "max_active_runs", None)
            if kind_cap is not None:
                # Kinds may lower (never raise) per-tenant concurrency (006 campaign profile).
                cap = kind_cap(data)
                if cap:
                    max_active = max(1, min(max_active, int(cap)))
            ticket = Ticket(
                run_id=run_id,
                tenant_id=ctx.tenant_id,
                weight=plan.weight,
                max_active=max_active,
            )
            self.queue.enqueue(ticket, plan.max_queued_runs)
            try:
                entry_id = await self.ledger.reserve(ctx, run_id, estimate)
            except BaseException:
                self.queue.cancel(ticket)
                raise

            run = Run(
                id=run_id,
                tenantId=ctx.tenant_id,
                kind=kind.name,
                input=data.model_dump(by_alias=True, exclude_none=True),
                requestedBy=ctx.user_id,
                gate=decision.as_doc(),
                credits=RunCredits(estimated=estimate, reserved=estimate),
                reserveEntryId=entry_id,
                image=image_block,
                campaign=campaign_block,
                traceId=current_trace_id(),
                createdAt=iso(),
            )
            active = ActiveRun(
                run_id=run_id, tenant_id=ctx.tenant_id, kind=kind.name, ctx=ctx, ticket=ticket
            )
            self.registry.add(active)
            try:
                after_admit = getattr(kind, "after_admit", None)
                if after_admit is not None:
                    await after_admit(ctx, data, run_id)
                await self.runs.create(ctx, run)
                await self.events.append(
                    ctx,
                    run_id,
                    "run.accepted",
                    {"kind": kind.name, "state": "queued", "estimatedCredits": estimate},
                )
            except BaseException:
                self.registry.remove(run_id)
                self.queue.cancel(ticket)
                await self.ledger.refund(ctx, run_id, estimate, "admission_failed")
                raise
            # The task copies the current context, so `jr.run.execute` continues this trace.
            active.task = asyncio.create_task(self._execute(active, run, data))
            set_canonical(current, run=run_id, outcome="ok")
            return RunAccepted(runId=run_id, estimatedCredits=estimate)

    # Execution -----------------------------------------------------------------------------

    async def _wait_for_slot(self, active: ActiveRun) -> bool:
        """Wait for a queue slot, emitting `status.waiting_quota`; False when cancelled."""
        ticket = active.ticket
        last_position = 0
        with span("jr.queue.wait", tenant=active.tenant_id, run=active.run_id):
            while not ticket.granted.is_set():
                if active.cancel_requested:
                    return False
                if ticket.position and ticket.position != last_position:
                    last_position = ticket.position
                    await self.events.append(
                        active.ctx,
                        active.run_id,
                        "status.waiting_quota",
                        {"position": ticket.position, "resource": "runs"},
                    )
                ticket.changed.clear()
                if ticket.granted.is_set() or active.cancel_requested:
                    continue
                await ticket.changed.wait()
        return not active.cancel_requested

    async def _execute(self, active: ActiveRun, run: Run, data: Any) -> None:
        ctx = active.ctx
        kind = get_kind(run.kind)
        reserved = run.credits.reserved
        try:
            if not await self._wait_for_slot(active):
                settlement = await self.ledger.refund(ctx, run.id, reserved, "cancelled")
                await self._finish(active, run, "cancelled", "user_cancelled", None, settlement)
                return

            run.state = "running"
            run.startedAt = iso()
            run.lastSeq = self.events.last_seq(run.id)
            await self.runs.update(ctx, run)
            active.started = True
            await self.events.append(ctx, run.id, "run.started", {"state": "running"})

            async def emit(event_type: str, payload: dict[str, Any]) -> dict[str, Any]:
                return await self.events.append(ctx, run.id, event_type, payload)

            async def save() -> None:
                if not active.finalized:
                    await self.runs.update(ctx, run)

            with span("jr.run.execute", tenant=ctx.tenant_id, run=run.id, run_kind=run.kind) as sp:
                try:
                    result = await kind.execute(
                        ExecutionContext(
                            ctx=ctx,
                            run_id=run.id,
                            emit=emit,
                            cancelled=lambda: active.cancel_requested,
                            reserved=reserved,
                            sleep=self.sleep,
                            image=run.image,
                            campaign=run.campaign,
                            save=save,
                        ),
                        data,
                    )
                except RunFailed as failed:
                    set_canonical(sp, outcome="refused" if failed.state == "blocked" else "failed")
                    if failed.state != "blocked" and failed.actual_credits > 0:
                        # Completed operations are charged; the rest is refunded (006 FR-064).
                        settlement = await self.ledger.settle(
                            ctx, run.id, reserved, failed.actual_credits, failed.reason
                        )
                    else:
                        settlement = await self.ledger.refund(ctx, run.id, reserved, failed.reason)
                    await self._finish(
                        active, run, failed.state, failed.reason, failed.code, settlement
                    )
                    return
                except RunCancelled as cancelled:
                    set_canonical(sp, outcome="cancelled")
                    settlement = await self.ledger.settle(
                        ctx, run.id, reserved, cancelled.actual_credits, "cancelled"
                    )
                    await self._finish(active, run, "cancelled", "user_cancelled", None, settlement)
                    return
                set_canonical(
                    sp,
                    outcome=_success_outcome(result.result),
                    cost_usd_total=result.cost_usd,
                )
            settlement = await self.ledger.settle(ctx, run.id, reserved, result.actual_credits)
            await self._finish(
                active, run, "succeeded", result.reason, None, settlement, result=result.result
            )
        except asyncio.CancelledError:
            # api shutdown: restart recovery ends the run (research R9).
            raise
        except Exception:
            logger.exception("Run %s failed", run.id)
            await self._finalize_failed(active, run, reserved)
        finally:
            self.queue.release(active.ticket)
            self.registry.remove(run.id)
            self.events.forget(run.id)

    async def _finalize_failed(self, active: ActiveRun, run: Run, reserved: int) -> None:
        """End a run whose execution raised. The same outage that failed the run (Cosmos or token
        endpoint unreachable) often fails the refund and terminal write too; one attempt left the
        run `running` and its slot held until a restart. Retry with backoff; refund and terminal
        write are idempotent (the ledger checks closed entries, `active.pending` replays only the
        terminal write)."""
        for attempt, delay in enumerate((0.0, *FINALIZE_RETRY_DELAYS_S), start=1):
            if delay:
                await self.sleep(delay)
            try:
                if active.pending is not None:
                    # Credits were already settled: retry the intended terminal write only.
                    await self._finish(active, run, *active.pending)
                else:
                    settlement = await self.ledger.refund(
                        active.ctx, run.id, reserved, "system_failure"
                    )
                    await self._finish(
                        active, run, "failed", "system_failure", "INTERNAL_ERROR", settlement
                    )
                return
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.warning(
                    "finalize attempt %d failed for run %s", attempt, run.id, exc_info=True
                )
        logger.error("Could not finalize failed run %s; restart recovery will end it", run.id)

    async def _finish(
        self,
        active: ActiveRun | None,
        run: Run,
        state: str,
        reason: str | None,
        code: str | None,
        settlement: Settlement,
        result: dict[str, Any] | None = None,
    ) -> None:
        assert active is not None
        if active.finalized:
            return
        active.pending = (state, reason, code, settlement, result)
        await self.write_terminal(active.ctx, run, state, reason, code, settlement, result)
        active.finalized = True
        _record_run_metrics(active.ctx, run, result)

    async def write_terminal(
        self,
        ctx: TenantContext,
        run: Run,
        state: str,
        reason: str | None,
        code: str | None,
        settlement: Settlement,
        result: dict[str, Any] | None = None,
    ) -> None:
        payload: dict[str, Any] = {"state": state, "credits": settlement.as_payload()}
        if reason:
            payload["reason"] = reason
        if code:
            payload["code"] = code
        if result:
            payload["result"] = result
        env = await self.events.append(ctx, run.id, TERMINAL_EVENT_FOR_STATE[state], payload)
        # The event store keeps exactly one terminal event; the run document follows it.
        data = env["data"]
        state = data.get("state", state)
        reason, code = data.get("reason"), data.get("code")
        settlement = Settlement(**data["credits"]) if "credits" in data else settlement
        run.state = state  # type: ignore[assignment]
        run.endedAt = iso()
        run.lastSeq = env["seq"]
        run.outcome = RunOutcome(reason=reason, code=code) if (reason or code) else None
        run.credits.actual = settlement.actual
        await self.runs.update(ctx, run)
        await self._notify_terminal(ctx, run)

    # Queries and cancel --------------------------------------------------------------------

    async def get(self, ctx: TenantContext, run_id: str) -> Run:
        run = await self.runs.get(ctx, run_id)
        if run is None:
            raise JrError("NOT_FOUND")
        return run

    def last_seq(self, run: Run) -> int:
        return max(run.lastSeq, self.events.last_seq(run.id))

    async def list(self, ctx: TenantContext, limit: int) -> list[Run]:
        return await self.runs.list(ctx, limit)

    async def cancel(self, ctx: TenantContext, run_id: str) -> Run:
        ctx.require("runs.cancel")
        run = await self.get(ctx, run_id)
        # Look up the registry after the read: a run that finished meanwhile is gone from it
        # and its terminal event is known to the event store.
        active = self.registry.get(ctx.tenant_id, run_id)
        terminal = self.events.terminal(run_id)
        if run.terminal or (active is None and terminal is not None):
            state = terminal["data"]["state"] if terminal else run.state
            raise JrError("RUN_NOT_CANCELLABLE", details={"state": state})
        run.cancelRequested = True
        if active is None:
            # Orphaned run (not tracked in memory): end it now. Ledger and event store are
            # idempotent per run, so a concurrent finish cannot refund or terminate twice.
            settlement = await self.ledger.refund(ctx, run.id, run.credits.reserved, "cancelled")
            await self.write_terminal(ctx, run, "cancelled", "user_cancelled", None, settlement)
            if run.state != "cancelled":
                raise JrError("RUN_NOT_CANCELLABLE", details={"state": run.state})
            return run
        active.cancel_requested = True
        active.ticket.changed.set()
        return run

    async def shutdown(self) -> None:
        await self.registry.shutdown()
