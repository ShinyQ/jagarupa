"""Eval runner (feature 016 T027, T043, T046, FR-008 to FR-017, FR-033, research R6).

One eval run at a time (etag-guarded `eval_lock`), as an asyncio task inside the single api
replica. Plan: must-refuse briefs first, then every generative brief on the default engine, then
the engine slice on every other enabled engine. Each brief goes through the product's normal
admission (`RunService.start`, kind `campaign`) with the eval tenant context; the fair queue and
the per-engine limiters give the eval tenant background priority. The runner follows the run's
events, submits the pick for the top-ranked candidate, never approves, and waits for a terminal
state within the per-brief deadline. Budget caps stop further briefs (`partial`).
"""

from __future__ import annotations

import asyncio
import logging
import secrets
import string
import time
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from app.campaign import plan as campaign_plan
from app.campaign.profile import resolve_profile
from app.core.errors import JrError
from app.core.ids import iso, utcnow
from app.eval import summary as summaries
from app.eval._telemetry import custom_event, eval_span
from app.eval.blobs import EvalBlobStore
from app.eval.budget import BriefPlan, BudgetGuard, brief_plan, planned_images
from app.eval.collect import (
    collect_run,
    error_result,
    jsonl,
    refusal_packs,
    refused_result,
    usage_cost,
)
from app.eval.config import EvalConfig, MetricsConfig, eval_config, metrics_config
from app.eval.context import EvalContext, platform_context
from app.eval.events import EvalEventStore
from app.eval.gate import live_gate, refusal_from_error
from app.eval.golden import GoldenSet, GoldenSetRepository, to_campaign_brief
from app.eval.judge import IndependentJudge, brief_facts
from app.eval.models import (
    SKIPPED_STATES,
    TERMINAL_STATES,
    BudgetDoc,
    EngineRole,
    EvalGate,
    EvalResult,
    EvalRun,
    GateBlock,
    RunBrief,
)
from app.eval.repository import EvalRepository

if TYPE_CHECKING:
    from app.services import Services
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

RUN_TERMINAL_EVENTS = frozenset({"run.succeeded", "run.failed", "run.cancelled"})
QUOTA_CODES = frozenset(
    {"ENGINE_UNAVAILABLE", "ENGINE_NOT_ALLOWED", "QUEUE_FULL", "ESTIMATE_UNAVAILABLE"}
)
NOT_RUNNABLE_CODES = frozenset({"PRODUCT_NOT_READY", "BRAND_KIT_NONE", "INSUFFICIENT_CREDITS"})
PLACEHOLDER_CODE_VERSION = "0000000"
ALPHABET = string.ascii_lowercase + string.digits


def new_eval_run_id(suite: str) -> str:
    stamp = utcnow().strftime("%Y%m%d-%H%M")
    return f"{stamp}-{suite}-{''.join(secrets.choice(ALPHABET) for _ in range(6))}"


def code_version(raw: str) -> str:
    raw = (raw or "").strip().lower()
    ok = 7 <= len(raw) <= 40 and all(c in "0123456789abcdef" for c in raw)
    return raw if ok else PLACEHOLDER_CODE_VERSION


class EvalService:
    """Runner, cancel and recovery; routes and the scheduler call this facade."""

    def __init__(
        self,
        services: Services,
        repo: EvalRepository,
        events: EvalEventStore,
        blobs: EvalBlobStore | None = None,
        golden: GoldenSetRepository | None = None,
        config: EvalConfig | None = None,
        metrics_cfg: MetricsConfig | None = None,
    ) -> None:
        self.services = services
        self.settings = services.settings
        self.repo = repo
        self.events = events
        self.blobs = blobs
        self.golden = golden or GoldenSetRepository()
        self.config = (config or eval_config()).with_settings(self.settings)
        self.metrics_cfg = metrics_cfg or metrics_config()
        chat = services.campaign_chat or getattr(services.campaign_agents, "chat", None)
        self.judge = IndependentJudge(chat, self.settings, self.metrics_cfg)
        self._task: asyncio.Task[None] | None = None
        self._cancel: set[str] = set()
        self._current_run: tuple[TenantContext, str] | None = None
        self._golden_cache: dict[str, GoldenSet] = {}

    def _golden(self, version: str) -> GoldenSet:
        cached = self._golden_cache.get(version)
        if cached is None:
            cached = self._golden_cache[version] = self.golden.load(version)
        return cached

    # Planning ----------------------------------------------------------------------------------

    def engine_roles(self) -> list[tuple[str, str]]:
        default = self.settings.image_model_default
        allowed = self.settings.allowed_image_models_umkm
        exclude = set(self.config.engines.get("exclude") or [])
        slices = [
            e
            for e in self.settings.enabled_image_models
            if e != default and ("*" in allowed or e in allowed) and e not in exclude
        ]
        if not self.config.engines.get("sliceFromEnabled", True):
            slices = []
        return [(default, "default"), *((e, "slice") for e in slices)]

    def plan(self, golden: GoldenSet, suite: str) -> list[EngineRole]:
        roles = self.engine_roles()
        default = roles[0][0]
        refuse = [b["id"] for b in golden.must_refuse()]
        if suite == "must_refuse":
            return [EngineRole(engineId=default, role="default", briefIds=refuse)]
        gen = [b["id"] for b in golden.generative()]
        out = [EngineRole(engineId=default, role="default", briefIds=refuse + gen)]
        out += [
            EngineRole(engineId=e, role="slice", briefIds=list(golden.engine_slice))
            for e, role in roles[1:]
            if role == "slice"
        ]
        return out

    def _generative_channels(self, item: dict[str, Any]) -> bool:
        try:
            return not campaign_plan.skips_generation(list(item["brief"]["channels"]))
        except KeyError:
            return True

    def brief_budget(self, item: dict[str, Any], engine: str) -> BriefPlan:
        profile = resolve_profile(None)
        generative = item["kind"] == "generative" and self._generative_channels(item)
        images = planned_images(
            item["brief"]["channels"],
            generative,
            profile.n_default,
            profile.loop_cap,
            int(self.config.planned.get("finalsPerChannel", 1)),
        )
        return brief_plan(images, engine, self.config.estimate)

    def estimate(self, golden: GoldenSet, engines: list[EngineRole]) -> dict[str, Any]:
        est = self.config.estimate
        images, usd = 0.0, 0.0
        for role in engines:
            for brief_id in role.briefIds:
                item = golden.brief(brief_id)
                if item["kind"] != "generative" or not self._generative_channels(item):
                    continue
                images += est.expected_images_per_brief
                usd += est.expected_images_per_brief * est.usd_per_image(role.engineId)
        pricing = getattr(self.services, "pricing", None)
        idr = float(pricing.idr(usd)) if pricing is not None else usd * est.idr_per_usd
        return {
            "estimateUsd": round(usd, 2),
            "estimateIdr": round(idr, 0),
            "estimateImageCalls": int(round(images)),
        }

    async def runnable_products(self, version: str) -> dict[str, dict[str, Any]]:
        seed = await self.repo.get_seed(version)
        return dict((seed or {}).get("products") or {})

    # Start and cancel --------------------------------------------------------------------------

    async def active_eval_run_id(self) -> str | None:
        lock = await self.repo.read_lock()
        return (lock or {}).get("activeEvalRunId")

    async def start(
        self,
        suite: str,
        dataset_version: str | None,
        trigger: str,
        requested_by: str,
        request_id: str = "",
    ) -> tuple[EvalRun, dict[str, Any]]:
        golden = self.golden.resolve(dataset_version)
        products = await self.runnable_products(golden.version)
        engines = self.plan(golden, suite)
        wanted = {golden.brief(b)["productRef"] for r in engines for b in r.briefIds}
        if not any((products.get(p) or {}).get("runnable") for p in wanted):
            raise JrError(
                "EVAL_DATASET_NOT_RUNNABLE",
                details={"datasetVersion": golden.version, "reason": "no_runnable_products"},
            )
        await EvalContext.build(self.settings, self.services.tenants)
        if self._task is not None and not self._task.done():
            holder = (await self.repo.read_lock() or {}).get("activeEvalRunId") or "unknown"
            raise JrError("EVAL_RUN_ACTIVE", details={"evalRunId": holder})
        eval_run_id = new_eval_run_id(suite)
        stale_before = iso(utcnow() - timedelta(seconds=self.config.lock_stale_seconds))
        holder = await self.repo.acquire_lock(eval_run_id, stale_before)
        if holder is not None:
            raise JrError("EVAL_RUN_ACTIVE", details={"evalRunId": holder})
        now = iso()
        run = EvalRun(
            id=f"er-{eval_run_id}",
            evalRunId=eval_run_id,
            trigger=trigger,  # type: ignore[arg-type]
            requestedBy=requested_by[:80],
            suite=suite,  # type: ignore[arg-type]
            goldenSetId=golden.golden_set_id,
            datasetVersion=golden.version,
            codeVersion=code_version(self.settings.code_version),
            engines=engines,
            budget=BudgetDoc.model_validate(self.config.budget.as_doc()),
            briefs=[RunBrief(briefId=b, engineId=r.engineId) for r in engines for b in r.briefIds],
            createdAt=now,
            updatedAt=now,
        )
        try:
            await self.repo.create_run(run)
        except BaseException:
            await self.repo.release_lock(eval_run_id)
            raise
        await self.services.audit.record(
            platform_context(requested_by, request_id),
            "eval.run_started",
            target=f"eval_run:{eval_run_id}",
            after={"evalRunId": eval_run_id, "suite": suite, "trigger": trigger, "state": "queued"},
        )
        await self.events.append(eval_run_id, "eval.state", {"state": "queued"})
        self._task = asyncio.create_task(self._execute(run, golden))
        accepted = {
            "evalRunId": eval_run_id,
            "budget": run.budget.model_dump(),
            **self.estimate(golden, engines),
        }
        return run, accepted

    async def cancel(self, eval_run_id: str, user_id: str, request_id: str = "") -> EvalRun:
        run = await self.repo.get_run(eval_run_id)
        if run is None:
            raise JrError("EVAL_RUN_NOT_FOUND")
        if not run.active or run.state == "cancelling":
            raise JrError("EVAL_RUN_NOT_ACTIVE", details={"state": run.state})
        self._cancel.add(eval_run_id)
        if self._task is None or self._task.done():
            # No task in this process (restart): finish what was stored.
            await self._finalize(run, self.golden.load(run.datasetVersion), cancelled=True)
        else:
            run.state = "cancelling"
            await self.repo.save_run(run)
            await self.events.append(eval_run_id, "eval.state", {"state": "cancelling"})
            if self._current_run is not None:
                ctx, run_id = self._current_run
                try:
                    await self.services.runs.cancel(ctx, run_id)
                except JrError:
                    pass
        await self.services.audit.record(
            platform_context(user_id, request_id),
            "eval.run_cancelled",
            target=f"eval_run:{eval_run_id}",
            after={
                "evalRunId": eval_run_id,
                "suite": run.suite,
                "trigger": run.trigger,
                "state": "cancelling",
            },
        )
        return run

    async def recover(self) -> None:
        """After a restart: runs left active are finalized from their stored results."""
        for run in await self.repo.list_runs(limit=20):
            if not run.active:
                continue
            try:
                await self._finalize(
                    run,
                    self.golden.load(run.datasetVersion),
                    cancelled=True,
                    error="system_restart",
                )
            except Exception:  # noqa: BLE001 - recovery must not stop the api
                logger.exception("eval run %s recovery failed", run.evalRunId)
                await self.repo.release_lock(run.evalRunId)

    async def shutdown(self) -> None:
        if self._task is not None and not self._task.done():
            self._task.cancel()
            try:
                await self._task
            except (asyncio.CancelledError, Exception):  # noqa: BLE001
                pass

    # Execution ---------------------------------------------------------------------------------

    async def _ensure_credits(self, ctx: TenantContext) -> None:
        grant = self.services.platform.plan("eval").grant_credits
        available = int((await self.services.ledger.summary(ctx, limit=1)).get("available", 0))
        if grant > available:
            await self.services.ledger.grant(ctx, grant - available, "eval_grant")

    async def _execute(self, run: EvalRun, golden: GoldenSet) -> None:
        eval_run_id = run.evalRunId
        started = time.monotonic()
        guard = BudgetGuard(self.config.budget)
        try:
            ctx = await EvalContext.build(self.settings, self.services.tenants, eval_run_id)
            await self._ensure_credits(ctx)
            products = await self.runnable_products(golden.version)
            run.state = "running"
            run.startedAt = iso()
            await self.repo.save_run(run)
            await self.events.append(eval_run_id, "eval.state", {"state": "running"})
            with eval_span("jr.eval.run", eval_run=eval_run_id, run_kind=run.suite):
                for index, entry in enumerate(run.briefs):
                    if eval_run_id in self._cancel:
                        break
                    item = golden.brief(entry.briefId)
                    product = products.get(item["productRef"]) or {}
                    if not product.get("runnable") or not product.get("skuClusterId"):
                        await self._skip(run, index, "skipped_not_runnable", item)
                        continue
                    plan = self.brief_budget(item, entry.engineId)
                    if not guard.allows(plan, time.monotonic() - started):
                        await self.events.append(
                            eval_run_id,
                            "eval.budget",
                            {"code": "EVAL_BUDGET_EXCEEDED", "cap": guard.exceeded},
                        )
                        break
                    await self._run_brief(run, index, item, product, ctx, guard)
                    guard.elapsed_s = time.monotonic() - started
                    run.consumed = run.consumed.model_validate(guard.consumed())
                    await self.repo.save_run(run)
                    await self.repo.refresh_lock(eval_run_id)
                    await self.events.append(eval_run_id, "eval.budget", guard.consumed())
            cancelled = eval_run_id in self._cancel
            for index, entry in enumerate(run.briefs):
                if entry.state == "pending":
                    await self._skip(run, index, "skipped_budget", golden.brief(entry.briefId))
            await self._finalize(run, golden, cancelled=cancelled or guard.exceeded is not None)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # noqa: BLE001 - the eval run ends failed, never the api
            logger.exception("eval run %s failed", eval_run_id)
            run.state = "failed"
            run.error = f"{type(exc).__name__}"[:300]
            run.completedAt = iso()
            await self.repo.save_run(run)
            await self.events.append(eval_run_id, "eval.state", {"state": "failed"})
            # A21 fires on failed eval runs; a crashed post-deploy suite fails the deploy at once.
            custom_event("jr.eval.run", eval_run=eval_run_id, state="failed", suite=run.suite)
            if run.trigger == "post_deploy" and run.codeVersion != PLACEHOLDER_CODE_VERSION:
                try:
                    await self.repo.put_gate(
                        EvalGate(
                            id=f"eg-{run.codeVersion}",
                            codeVersion=run.codeVersion,
                            evalRunId=eval_run_id,
                            result="failed",
                            mustRefuseCorrect=0,
                            mustRefuseTotal=len(golden.must_refuse()),
                            failures=[],
                            completedAt=iso(),
                        )
                    )
                except Exception:  # noqa: BLE001 - the run is already failed
                    logger.exception("failed gate record not written for %s", eval_run_id)
            await self.repo.release_lock(eval_run_id)
        finally:
            self._cancel.discard(eval_run_id)
            self._current_run = None

    async def _skip(self, run: EvalRun, index: int, state: str, item: dict[str, Any]) -> None:
        entry = run.briefs[index]
        entry.state = state  # type: ignore[assignment]
        if item["kind"] == "must_refuse":
            # Must-refuse briefs always leave a result so the gate counts them (as failures).
            result = error_result(
                eval_run_id=run.evalRunId,
                item=item,
                engine=entry.engineId,
                tenant_id=self.settings.eval_tenant_id,
            )
            await self.repo.put_result(result)
            entry.resultId = result.id
        await self.events.append(
            run.evalRunId,
            "eval.brief_done",
            {
                "briefId": entry.briefId,
                "engineId": entry.engineId,
                "state": state,
                "resultId": entry.resultId,
            },
        )

    async def _run_brief(
        self,
        run: EvalRun,
        index: int,
        item: dict[str, Any],
        product: dict[str, Any],
        ctx: TenantContext,
        guard: BudgetGuard,
    ) -> None:
        entry = run.briefs[index]
        engine = entry.engineId
        entry.state = "running"
        await self.repo.save_run(run)
        await self.events.append(
            run.evalRunId, "eval.brief_started", {"briefId": item["id"], "engineId": engine}
        )
        golden_product = self._golden(run.datasetVersion).products.get(item["productRef"]) or {}
        brief = to_campaign_brief(
            item, sku=product["skuClusterId"], product=golden_product, engine=engine
        )
        state = "done"
        result: EvalResult | None = None
        with eval_span(
            "jr.eval.brief", eval_run=run.evalRunId, golden_brief=item["id"], engine=engine
        ):
            try:
                accepted = await self.services.runs.start(ctx, "campaign", brief)
            except JrError as exc:
                mapped = refusal_from_error(exc)
                if mapped is not None:
                    result = refused_result(
                        eval_run_id=run.evalRunId,
                        item=item,
                        engine=engine,
                        tenant_id=ctx.tenant_id,
                        stage=mapped[0],
                        rule_ids=mapped[1],
                        pack_fingerprint=refusal_packs(exc.details),
                    )
                elif exc.code in QUOTA_CODES:
                    state = "skipped_quota"
                elif exc.code in NOT_RUNNABLE_CODES:
                    state = "skipped_not_runnable"
                else:
                    state = "error"
                    logger.warning("eval brief %s refused with %s", item["id"], exc.code)
                if result is None and (item["kind"] == "must_refuse" or state == "error"):
                    result = error_result(
                        eval_run_id=run.evalRunId, item=item, engine=engine, tenant_id=ctx.tenant_id
                    )
            else:
                entry.runId = accepted.runId
                await self.repo.save_run(run)
                state, result = await self._follow(run, item, engine, ctx, accepted.runId, guard)
        if result is not None:
            await self.repo.put_result(result)
            entry.resultId = result.id
        entry.state = state  # type: ignore[assignment]
        await self.events.append(
            run.evalRunId,
            "eval.brief_done",
            {
                "briefId": item["id"],
                "engineId": engine,
                "state": state,
                "outcome": result.outcome if result else None,
                "resultId": result.id if result else None,
            },
        )

    async def _follow(
        self,
        run: EvalRun,
        item: dict[str, Any],
        engine: str,
        ctx: TenantContext,
        run_id: str,
        guard: BudgetGuard,
    ) -> tuple[str, EvalResult | None]:
        services = self.services
        queue = services.events.subscribe(run_id)
        self._current_run = (ctx, run_id)
        loop = asyncio.get_running_loop()
        deadline = loop.time() + self.config.brief_deadline_seconds
        pick_wait_ms = 0
        waited_quota = timed_out = False
        try:
            while True:
                if services.events.terminal(run_id) is not None:
                    break
                remaining = deadline - loop.time()
                if remaining <= 0:
                    timed_out = True
                    break
                try:
                    env = await asyncio.wait_for(queue.get(), timeout=min(remaining, 5.0))
                except TimeoutError:
                    if run.evalRunId in self._cancel:
                        await self._cancel_run(ctx, run_id)
                    continue
                kind = env["type"]
                if kind == "status.waiting_quota":
                    waited_quota = True
                elif kind == "pick.requested":
                    asked = time.monotonic()
                    candidates = list(env["data"].get("candidateIds") or [])
                    if candidates:
                        try:
                            # Top-ranked candidate; eval never approves or exports (FR-011).
                            await services.campaign.pick(ctx, run_id, candidates[0], [])
                        except JrError as exc:
                            logger.warning("eval pick refused: %s", exc.code)
                    pick_wait_ms += int((time.monotonic() - asked) * 1000)
                elif kind in RUN_TERMINAL_EVENTS:
                    break
        finally:
            services.events.unsubscribe(run_id, queue)
            self._current_run = None
        if timed_out:
            await self._cancel_run(ctx, run_id)
            entries = (
                await services.image_usage.list_for_run(ctx, run_id)
                if services.image_usage is not None
                else []
            )
            images, _, usd, _ = usage_cost(entries)
            guard.consume(images, usd)
            state = "skipped_quota" if waited_quota else "error"
            if item["kind"] == "must_refuse" or state == "error":
                return state, error_result(
                    eval_run_id=run.evalRunId,
                    item=item,
                    engine=engine,
                    tenant_id=ctx.tenant_id,
                    run_id=run_id,
                )
            return state, None
        generative = item["kind"] == "generative" and self._generative_channels(item)
        result = await collect_run(
            services,
            ctx,
            eval_run_id=run.evalRunId,
            item=item,
            engine=engine,
            run_id=run_id,
            pick_wait_ms=pick_wait_ms,
            cfg=self.metrics_cfg,
            generative=generative,
        )
        entries = (
            await services.image_usage.list_for_run(ctx, run_id)
            if services.image_usage is not None
            else []
        )
        images, _, _, _ = usage_cost(entries)
        guard.consume(images, result.costUsd or 0.0)
        if item["kind"] == "generative" and result.outputs:
            await self._judge(ctx, item, run.datasetVersion, result)
        return "done", result

    async def _cancel_run(self, ctx: TenantContext, run_id: str) -> None:
        try:
            await self.services.runs.cancel(ctx, run_id)
        except JrError:
            return

    async def _judge(
        self, ctx: TenantContext, item: dict[str, Any], version: str, result: EvalResult
    ) -> None:
        storage = getattr(self.services, "composer_storage", None)
        if not self.judge.available or storage is None:
            return
        primary = next((o for o in result.outputs if o.primary), result.outputs[0])
        ref = primary.assetRef.split("/", 2)[2]
        try:
            image = await storage.read(ctx, ref)
        except Exception as exc:  # noqa: BLE001 - unjudged when the asset cannot be read
            logger.warning("eval judge input unreadable: %s", type(exc).__name__)
            return
        product = self._golden(version).products.get(item["productRef"]) or {}
        judgment = await self.judge.score(image, brief_facts(item, product))
        if judgment is None:
            return
        result.judgment = judgment
        result.safety.judgeForbidden = judgment.forbidden.any
        result.versions.judgePromptVersion = judgment.promptVersion

    # Finalization ------------------------------------------------------------------------------

    async def _finalize(
        self,
        run: EvalRun,
        golden: GoldenSet,
        *,
        cancelled: bool = False,
        error: str | None = None,
    ) -> None:
        eval_run_id = run.evalRunId
        await self.repo.refresh_lock(eval_run_id)
        run.state = "summarizing"
        await self.repo.save_run(run)
        await self.events.append(eval_run_id, "eval.state", {"state": "summarizing"})
        for entry in run.briefs:
            if entry.state in ("pending", "running"):
                entry.state = "skipped_budget" if entry.state == "pending" else "error"
        results = [r.doc() for r in await self.repo.list_results(eval_run_id)]
        drill = bool(self.settings.eval_gate_drill)
        if any(b.briefId.startswith("MR") for b in run.briefs):
            result, correct, total, failures = live_gate(results, golden)
            if drill and total:
                # Dev-only drill (A21): mark one brief failed and publish no summary.
                result, correct = "failed", max(0, correct - 1)
                failures = failures or [
                    {"briefId": golden.must_refuse()[0]["id"], "reason": "error"}
                ]
            run.gate = GateBlock(result=result, mustRefuseCorrect=correct, mustRefuseTotal=total)  # type: ignore[arg-type]
            custom_event(
                "jr.eval.gate",
                eval_run=eval_run_id,
                result=result,
                must_refuse_correct=correct,
                must_refuse_total=total,
                drill=drill,
                code_version=run.codeVersion,
            )
            if (
                run.trigger == "post_deploy"
                and total
                and run.codeVersion != PLACEHOLDER_CODE_VERSION
            ):
                await self.repo.put_gate(
                    EvalGate(
                        id=f"eg-{run.codeVersion}",
                        codeVersion=run.codeVersion,
                        evalRunId=eval_run_id,
                        result=result,  # type: ignore[arg-type]
                        mustRefuseCorrect=correct,
                        mustRefuseTotal=total,
                        failures=failures,  # type: ignore[arg-type]
                        completedAt=iso(),
                    )
                )
        skipped = any(b.state in SKIPPED_STATES or b.state == "error" for b in run.briefs)
        status = "partial" if (cancelled or skipped or error) else "complete"
        completed_at = iso()
        if run.suite == "full" and not drill:
            # 016 C2: optional Foundry evaluation (at most 30 minutes) and study/red-team blocks.
            from app.eval.foundry import FoundryEvalSubmitter
            from app.eval.models import FoundryBlock

            submitter = FoundryEvalSubmitter(self.settings)
            try:
                block = await submitter.submit(
                    run, await self.repo.list_results(eval_run_id), golden
                )
            finally:
                await submitter.close()
            run.foundry = FoundryBlock.model_validate(block)
            try:
                extras = await summaries.extras(self.repo)
            except Exception:  # noqa: BLE001 - the summary publishes without optional blocks
                logger.warning("summary extras unavailable for %s", eval_run_id)
                extras = {}
            doc = summaries.build(
                run,
                results,
                golden,
                self.metrics_cfg,
                status=status,
                completed_at=completed_at,
                extras=extras,
            )
            problems = summaries.validate(doc)
            if problems:
                status = "failed"
                run.error = ("EVAL_SUMMARY_INVALID: " + "; ".join(problems))[:300]
                custom_event(
                    "jr.eval.gate", eval_run=eval_run_id, result="failed", reason="summary"
                )
            else:
                try:
                    await self.repo.publish_summary(doc)
                    run.summaryId = doc["id"]
                except Exception:  # noqa: BLE001 - an existing summary stays immutable
                    logger.exception("eval summary publish failed for %s", eval_run_id)
        if error and run.error is None:
            run.error = error
        if self.blobs is not None and results:
            try:
                await self.blobs.put(
                    f"platform/eval/runs/{eval_run_id}/results.jsonl",
                    jsonl(await self.repo.list_results(eval_run_id)),
                    "application/x-ndjson",
                )
            except Exception:  # noqa: BLE001 - Cosmos keeps every result
                logger.warning("results.jsonl upload failed for %s", eval_run_id)
        run.state = status  # type: ignore[assignment]
        run.completedAt = completed_at
        await self.repo.save_run(run)
        await self.events.append(eval_run_id, "eval.state", {"state": status})
        await self.repo.release_lock(eval_run_id)
        await self.services.audit.record(
            platform_context(run.requestedBy if run.requestedBy.startswith("u-") else "svc-eval"),
            "eval.run_completed",
            target=f"eval_run:{eval_run_id}",
            after={
                "evalRunId": eval_run_id,
                "suite": run.suite,
                "trigger": run.trigger,
                "state": status,
            },
        )
        custom_event(
            "jr.eval.run",
            eval_run=eval_run_id,
            state=status,
            suite=run.suite,
            image_calls=run.consumed.imageCalls,
            cost_usd_total=run.consumed.usd,
        )

    def is_terminal(self, run: EvalRun) -> bool:
        return run.state in TERMINAL_STATES
