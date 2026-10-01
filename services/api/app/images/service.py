"""`ImageService`: the only entry point of the image engine layer (contracts/README).

- `resolve_engine` / `admit` (admission, FR-008 to FR-009, FR-019): requested or effective
  default engine, offering, tenant allowlist, availability, preview gate, parity-hidden.
- `estimate` and `catalog_view` (FR-006, FR-007, FR-016 to FR-018).
- `render` (FR-021 to FR-056): quality policy and ceiling, size planning, reference trimming,
  per-engine pacing with weighted-fair waiters, 429 backoff inside the wait budget, one retry on
  5xx or timeout, consented sticky fallback, mandatory Content Safety through `SafeProvider`,
  partial frames, synthetic progress, raw and fitted storage, provenance, generation record,
  usage entry, `image.*` events and spans, one safer retry then `guardrail.blocked` G4.
"""

from __future__ import annotations

import asyncio
import contextlib
import io
import logging
import math
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any

from app.core.errors import JrError
from app.core.ids import iso, ulid
from app.images import sizing
from app.images.capabilities import (
    CostEstimate,
    EngineChoice,
    ImageCapabilities,
    ImageOp,
    ImageResult,
    RenderPlan,
    SafetyDecision,
    Size,
)
from app.images.catalog import ImageCatalog
from app.images.fallback import Reason, eligible, next_engine
from app.images.limiter import GateRegistry
from app.images.pricing import Pricing, Usage
from app.images.provenance import c2pa_present, encode_working_copy, image_format, summary
from app.images.providers.base import ProviderError
from app.images.providers.registry import ProviderRegistry, prepare_request
from app.images.quality import ImagePolicy, engine_quality
from app.images.repository import DOC_TYPE, GenerationRepository
from app.images.safety import ImageSafety, SafetyDiscarded, SafetyUnavailable
from app.images.scenes import SceneCatalog
from app.images.storage import (
    CONTAINER,
    ImageBlobStore,
    event_ref,
    fit_relative,
    partial_relative,
    raw_relative,
)
from app.images.telemetry import image_span, set_image_attrs
from app.images.usage import UsageRepository, usage_entry
from app.runs.kinds.base import RunCancelled, RunFailed
from app.telemetry.metrics import record_image_call, record_image_throttled
from app.telemetry.spans import is_eval_tenant, record_cost
from app.tenancy.audit import AuditWriter
from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

Emit = Callable[[str, dict[str, Any]], Awaitable[Any]]
GEN_ID_PATTERN = r"^g-[0-9A-Za-z]{10,40}$"


@dataclass
class RenderRun:
    """Per-run render state owned by the calling run kind. `image` is the run document's
    `image` block (mutated here; persisted by the run lifecycle)."""

    run_id: str
    emit: Emit
    cancelled: Callable[[], bool]
    image: dict[str, Any]
    reserved_image_credits: int
    remaining_plan: RenderPlan | None = None
    used_credits: float = 0.0
    used_usd: float = 0.0
    operations: int = 0
    discarded: int = 0
    blocks: int = 0
    generations: list[str] = field(default_factory=list)

    @property
    def served_engine(self) -> str:
        return self.image["servedEngine"]

    def actual(self, pricing: Pricing) -> dict[str, Any]:
        return {
            "usd": round(self.used_usd, 6),
            "idr": pricing.idr(self.used_usd),
            "credits": Pricing.actual_credits(self.used_credits, self.reserved_image_credits),
            "operations": self.operations,
            "discarded": self.discarded,
        }


class _Blocked(Exception):
    def __init__(self, stage: str, category: str | None) -> None:
        super().__init__(stage)
        self.stage = stage
        self.category = category or "Unknown"


class _Unavailable(Exception):
    pass


class ImageService:
    def __init__(
        self,
        *,
        catalog: ImageCatalog,
        pricing: Pricing,
        policy: ImagePolicy,
        scenes: SceneCatalog,
        registry: ProviderRegistry,
        gates: GateRegistry,
        generations: GenerationRepository,
        usage: UsageRepository,
        blobs: ImageBlobStore,
        audit: AuditWriter,
        safety: ImageSafety,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.catalog = catalog
        self.pricing = pricing
        self.policy = policy
        self.scenes = scenes
        self.registry = registry
        self.gates = gates
        self.generations = generations
        self.usage = usage
        self.blobs = blobs
        self.audit = audit
        self.safety = safety
        self.clock = clock

    # Catalog and estimates ------------------------------------------------------------------

    def capabilities(self, engine_id: str) -> ImageCapabilities:
        return self.catalog.capabilities(engine_id)

    def default_plan(self) -> RenderPlan:
        return RenderPlan.model_validate(self.policy.default_plan)

    def estimate(
        self, ctx: TenantContext, plan: RenderPlan, engine_id: str | None = None
    ) -> list[CostEstimate]:
        del ctx  # prices are platform data; the tenant only scopes the caller
        engines = [engine_id] if engine_id else self.catalog.offering()
        return [self.pricing.estimate(e, plan) for e in engines]

    def auto_fallback(self, ctx: TenantContext) -> bool:
        return self.catalog.auto_fallback(ctx.tenant.settings, self.policy.auto_fallback_default)

    def catalog_view(self, ctx: TenantContext) -> dict[str, Any]:
        settings = ctx.tenant.settings
        allowed = self.catalog.normalized_allowed(settings)
        effective = self.catalog.effective_default(settings)
        plan = self.default_plan()
        items = []
        for engine_id in self.catalog.offering():
            cfg = self.catalog.config(engine_id)
            caps = self.catalog.capabilities(engine_id)
            parity = self.catalog.parity_entry(engine_id).status
            items.append(
                {
                    "id": engine_id,
                    "labelKey": cfg.label_key,
                    "speedBadge": cfg.speed_badge,
                    "capabilityBadges": cfg.capability_badges,
                    "maxReferenceImages": caps.max_reference_images,
                    "preview": cfg.preview,
                    "parityStatus": "measured" if parity == "measured" else "unmeasured",
                    "allowed": engine_id in allowed and self.catalog.selectable(engine_id),
                    "isDefault": engine_id == effective,
                    "availability": self.catalog.availability(engine_id),
                    "estimate": self.pricing.estimate(engine_id, plan).model_dump(by_alias=True),
                }
            )
        return {
            "items": items,
            "effectiveDefault": effective,
            "autoFallback": self.auto_fallback(ctx),
            "autoFallbackPlatform": self.catalog.auto_fallback_platform,
            "settingsNotice": self.catalog.settings_notice(settings),
        }

    # Admission ------------------------------------------------------------------------------

    def resolve_engine(
        self, ctx: TenantContext, requested: str | None, allow_fallback: bool | None
    ) -> EngineChoice:
        settings = ctx.tenant.settings
        if requested:
            engine_id = self.catalog.normalize(requested)
            if engine_id is None:
                raise JrError(
                    "ENGINE_NOT_ALLOWED", details={"engine": requested, "reason": "unknown_engine"}
                )
            refusal = self.catalog.refusal(engine_id)
            if refusal is not None:
                raise JrError(refusal[0], details=refusal[1])
            if engine_id not in self.catalog.normalized_allowed(settings):
                raise JrError(
                    "ENGINE_NOT_ALLOWED", details={"engine": engine_id, "reason": "not_allowed"}
                )
        else:
            engine_id = self.catalog.effective_default(settings)
            refusal = self.catalog.refusal(engine_id)
            if refusal is not None:
                raise JrError(refusal[0], details=refusal[1])
        consent = self.auto_fallback(ctx) if allow_fallback is None else allow_fallback
        return EngineChoice(engine_id=engine_id, allow_fallback=consent, requested=requested)

    def plan_summary(self, plan: RenderPlan) -> dict[str, Any]:
        return {
            "targets": [
                {"ratio": t.ratio, "width": t.width, "height": t.height} for t in plan.targets
            ],
            "draftsPerTarget": plan.drafts_per_target,
            "finalsPerTarget": plan.finals_per_target,
            "iterationCap": (
                plan.refine_cap if plan.refine_cap is not None else self.policy.iteration_cap
            ),
            "expectedRefines": (
                plan.expected_refines
                if plan.expected_refines is not None
                else self.policy.expected_refines
            ),
            "qualities": dict(self.policy.quality),
        }

    def admit(
        self,
        ctx: TenantContext,
        requested: str | None,
        allow_fallback: bool | None,
        plan: RenderPlan,
    ) -> tuple[dict[str, Any], int]:
        """Resolve and price at admission; returns the run `image` block and image credits.
        Raises before any reservation, so refusals reserve nothing (FR-009)."""
        choice = self.resolve_engine(ctx, requested, allow_fallback)
        estimate = self.pricing.estimate(choice.engine_id, plan)
        block = {
            "requestedEngine": choice.engine_id,
            "servedEngine": choice.engine_id,
            "fallbackFrom": None,
            "allowFallback": choice.allow_fallback,
            "plan": self.plan_summary(plan),
            "estimate": estimate.model_dump(by_alias=True),
            "actual": None,
            "switches": [],
        }
        return block, estimate.credits

    # Render ---------------------------------------------------------------------------------

    async def render(
        self, ctx: TenantContext, run: RenderRun, op: ImageOp, emit: Emit | None = None
    ) -> ImageResult:
        if emit is not None:
            run.emit = emit
        level = self.policy.resolve(op.stage)
        if op.quality:
            level = self.policy.guard(op.stage, op.quality)
        while True:
            try:
                return await self._render_with_pacing(ctx, run, op, level, safer=run.blocks > 0)
            except _Blocked as blocked:
                run.blocks += 1
                if run.blocks >= 2:
                    reason = (
                        "image_prompt_blocked"
                        if blocked.stage == "prompt"
                        else ("image_output_blocked")
                    )
                    await run.emit(
                        "guardrail.blocked",
                        {"stage": "G4", "reasonCode": reason, "category": blocked.category},
                    )
                    raise RunFailed("", reason=reason, state="blocked") from None

    def _fallback_allowed(self, run: RenderRun) -> bool:
        return eligible(self.catalog.auto_fallback_platform, bool(run.image.get("allowFallback")))

    def _credits_for(self, engine_id: str, level: str, run: RenderRun) -> int:
        if run.remaining_plan is not None:
            return self.pricing.estimate(engine_id, run.remaining_plan).credits
        quality = engine_quality(self.catalog.config(engine_id).quality_map, level)
        return math.ceil(self.pricing.op_credits(engine_id, quality))

    async def _switch(
        self, ctx: TenantContext, run: RenderRun, op: ImageOp, level: str, reason: Reason
    ) -> bool:
        if not self._fallback_allowed(run) or run.image.get("switches"):
            return False  # consent missing, or already switched once (sticky)
        current = run.served_engine
        remaining = run.reserved_image_credits - run.used_credits
        allowed = self.catalog.normalized_allowed(ctx.tenant.settings)
        target = next_engine(
            self.catalog,
            current,
            allowed,
            op,
            lambda e: self._credits_for(e, level, run) <= remaining + 1e-9,
        )
        if target is None:
            return False
        if run.remaining_plan is not None:
            new = self.pricing.estimate(target, run.remaining_plan)
            credits, idr, approximate = new.credits, new.idr, new.approximate
        else:
            quality = engine_quality(self.catalog.config(target).quality_map, level)
            size = sizing.plan(
                self.catalog.capabilities(target), op.target.size, op.target.gen_request
            ).request
            from app.images.pricing import PlannedOp

            planned = PlannedOp(op.stage, op.operation, quality, size, len(op.references))
            credits = math.ceil(self.pricing.op_credits(target, quality))
            idr = self.pricing.idr(self.pricing.op_cost(target, planned))
            approximate = self.pricing.approximate(target)
        run.image["servedEngine"] = target
        run.image["fallbackFrom"] = run.image.get("fallbackFrom") or current
        run.image.setdefault("switches", []).append(
            {"from": current, "to": target, "reason": reason, "at": iso()}
        )
        await run.emit(
            "image.engine_switched",
            {
                "from": current,
                "to": target,
                "reason": reason,
                "estimate": {"credits": credits, "idr": idr, "approximate": approximate},
            },
        )
        return True

    async def _render_with_pacing(
        self, ctx: TenantContext, run: RenderRun, op: ImageOp, level: str, safer: bool
    ) -> ImageResult:
        started = self.clock()
        budget_deadline = started + self.policy.wait_budget_seconds
        hard_deadline = started + self.policy.max_wait_seconds
        throttles = 0
        server_failures = 0
        attempts = 0
        while True:
            engine_id = run.served_engine
            if run.cancelled():
                raise RunCancelled(self._charged(run))
            if self.catalog.availability(engine_id) != "available":
                if await self._switch(ctx, run, op, level, "capacity_zero"):
                    continue
                raise RunFailed("IMAGE_ENGINE_ERROR", reason="engine_unavailable")
            cfg = self.catalog.config(engine_id)
            gate = self.gates.get(engine_id, self.catalog.rate(engine_id), cfg.concurrency)
            deadline = budget_deadline if self._fallback_allowed(run) else hard_deadline
            deadline = min(max(deadline, self.clock()), hard_deadline)

            async def on_position(position: int, _engine: str = engine_id) -> None:
                await run.emit("status.waiting_quota", {"position": position, "resource": _engine})

            wait_start = self.clock()
            with image_span(
                "jr.image.wait",
                jagarupa__tenant=ctx.tenant_id,
                jagarupa__run=run.run_id,
                jagarupa__engine=engine_id,
            ) as wait_span:
                waiter = await gate.acquire(
                    ctx.tenant_id,
                    run.run_id,
                    timeout=max(0.0, deadline - self.clock()),
                    on_position=on_position,
                    cancelled=run.cancelled,
                )
                set_image_attrs(
                    wait_span, jagarupa__quota__wait_s=round(self.clock() - wait_start, 3)
                )
            if waiter is None:
                if run.cancelled():
                    raise RunCancelled(self._charged(run))
                if await self._switch(ctx, run, op, level, "throttled"):
                    budget_deadline = self.clock() + self.policy.wait_budget_seconds
                    throttles = server_failures = 0
                    continue
                if self.clock() < hard_deadline:
                    budget_deadline = hard_deadline
                    continue
                raise RunFailed("IMAGE_QUOTA_EXHAUSTED", reason="quota_exhausted")
            if run.cancelled():
                gate.release()
                raise RunCancelled(self._charged(run))
            attempts += 1
            wait_ms = int((self.clock() - started) * 1000)
            try:
                return await self._call(
                    ctx, run, op, engine_id, level, safer, attempts, wait_ms, throttled=throttles
                )
            except ProviderError as err:
                record_image_call(
                    engine=engine_id,
                    deployment=None,
                    outcome=err.kind,
                    eval_traffic=is_eval_tenant(ctx.tenant_id),
                )
                if err.kind == "throttled":
                    gate.throttled(self.clock(), err.retry_after)
                    throttles += 1
                    record_image_throttled(
                        engine=engine_id,
                        deployment=None,
                        eval_traffic=is_eval_tenant(ctx.tenant_id),
                    )
                    if throttles > self.policy.throttle_retries:
                        if await self._switch(ctx, run, op, level, "throttled"):
                            budget_deadline = self.clock() + self.policy.wait_budget_seconds
                            throttles = server_failures = 0
                            continue
                        if self.clock() >= hard_deadline:
                            raise RunFailed(
                                "IMAGE_QUOTA_EXHAUSTED", reason="quota_exhausted"
                            ) from None
                        budget_deadline = hard_deadline
                    continue
                if err.kind in ("unavailable", "timeout"):
                    server_failures += 1
                    if server_failures <= 1:
                        continue
                    if await self._switch(ctx, run, op, level, "unavailable"):
                        server_failures = throttles = 0
                        budget_deadline = self.clock() + self.policy.wait_budget_seconds
                        continue
                    raise RunFailed("IMAGE_ENGINE_ERROR", reason="engine_error") from None
                if err.kind == "content_filter":
                    raise _Blocked(err.stage, err.category) from None
                raise RunFailed("IMAGE_ENGINE_ERROR", reason="engine_error") from None
            except SafetyUnavailable:
                raise RunFailed("IMAGE_SAFETY_UNAVAILABLE", reason="safety_unavailable") from None
            finally:
                gate.release()

    def _charged(self, run: RenderRun) -> int:
        return Pricing.actual_credits(run.used_credits, run.reserved_image_credits)

    def _generation_doc(
        self,
        ctx: TenantContext,
        run: RenderRun,
        op: ImageOp,
        gen_id: str,
        engine_id: str,
        quality: str,
        request: Size,
        roles: list[str],
        dropped: int,
        masked: bool,
    ) -> dict[str, Any]:
        cfg = self.catalog.config(engine_id)
        return {
            "id": gen_id,
            "type": DOC_TYPE,
            "v": 1,
            "tenantId": ctx.tenant_id,
            "runId": run.run_id,
            "operation": op.operation,
            "stage": op.stage,
            "engineId": engine_id,
            "provider": cfg.provider,
            "model": cfg.model,
            "modelVersion": cfg.version,
            "deployment": self.catalog.deployment(engine_id),
            "resource": cfg.resource,
            "region": cfg.region,
            "quality": quality,
            "target": {
                "width": op.target.width,
                "height": op.target.height,
                "ratio": op.target.ratio,
            },
            "requested": {"width": request.width, "height": request.height},
            "delivered": None,
            "sizeMismatch": False,
            "fit": None,
            "references": {"count": len(roles), "roles": roles, "dropped": dropped},
            "masked": masked,
            "fallbackFrom": run.image.get("fallbackFrom"),
            "attempts": 1,
            "waitMs": 0,
            "renderMs": 0,
            "safety": SafetyDecision(required=False, action="not_required").as_doc(),
            "provenance": None,
            "raw": None,
            "working": None,
            "partials": 0,
            "usage": Usage(images=0).as_doc(),
            "costUsd": 0.0,
            "credits": 0.0,
            "status": "pending",
            "error": None,
            "createdAt": iso(),
            "endedAt": None,
        }

    @staticmethod
    async def _progress_once(run: RenderRun, engine_id: str) -> None:
        await run.emit(
            "run.progress",
            {
                "step": "image.render",
                "messageKey": "images.progress.rendering",
                "params": {"engine": engine_id},
            },
        )

    async def _progress(self, run: RenderRun, engine_id: str) -> None:
        """Synthetic progress for non-streaming engines, every 3 s while rendering (FR-032)."""
        while True:
            await asyncio.sleep(self.policy.progress_interval_seconds)
            await self._progress_once(run, engine_id)

    async def _charge(
        self,
        ctx: TenantContext,
        run: RenderRun,
        doc: dict[str, Any],
        usage: Usage,
        size: Size,
        refs: int,
    ) -> tuple[float, float]:
        engine_id, quality = doc["engineId"], doc["quality"]
        cost = self.pricing.usage_cost(engine_id, usage, size, quality, refs)
        credits = self.pricing.op_credits(engine_id, quality)
        run.used_usd += cost
        run.used_credits += credits
        run.operations += 1
        doc["usage"] = usage.as_doc()
        doc["costUsd"] = round(cost, 6)
        doc["credits"] = credits
        await self.usage.add(
            ctx,
            usage_entry(
                run_id=run.run_id,
                generation_id=doc["id"],
                engine_id=engine_id,
                operation=doc["operation"],
                quality=quality,
                requested=doc["requested"],
                units=usage.as_doc(),
                content_safety_calls=1 if doc["safety"]["required"] else 0,
                cost_usd=cost,
                credits=credits,
                price_table_version=self.pricing.table.price_table_version,
            ),
        )
        return cost, credits

    async def _drop_partials(self, ctx: TenantContext, refs: list[dict[str, str]]) -> None:
        for ref in refs:
            with contextlib.suppress(Exception):
                await self.blobs.delete(ctx, ref)

    async def _call(
        self,
        ctx: TenantContext,
        run: RenderRun,
        op: ImageOp,
        engine_id: str,
        level: str,
        safer: bool,
        attempts: int,
        wait_ms: int,
        throttled: int = 0,
    ) -> ImageResult:
        cfg = self.catalog.config(engine_id)
        caps = self.catalog.capabilities(engine_id)
        quality = engine_quality(cfg.quality_map, level)
        size_plan = sizing.plan(caps, op.target.size, op.target.gen_request)
        prepared = prepare_request(
            op,
            caps,
            size_plan,
            None if quality == "fixed" else quality,
            self.policy.no_text_suffix,
            int(cfg.request_style.get("partialImages", 0) or 0),
            extra_suffix=self.policy.safer_suffix if safer else "",
        )
        gen_id = f"g-{ulid()}"
        doc = self._generation_doc(
            ctx,
            run,
            op,
            gen_id,
            engine_id,
            quality,
            size_plan.request,
            prepared.roles,
            prepared.dropped,
            prepared.masked,
        )
        doc["attempts"] = min(6, attempts)
        doc["waitMs"] = wait_ms
        doc["safety"]["required"] = caps.safety_required
        await self.generations.create(ctx, doc)
        run.generations.append(gen_id)
        provider = self.registry.get(engine_id)
        call = provider.edit if op.operation == "edit" else provider.generate
        partial_refs: list[dict[str, str]] = []
        final = None
        render_start = self.clock()
        streaming = caps.streaming_partials and prepared.request.partial_images > 0
        progress = None
        if not streaming:
            await self._progress_once(run, engine_id)
            progress = asyncio.create_task(self._progress(run, engine_id))
        span_name = "jr.image.edit" if op.operation == "edit" else "jr.image.generate"
        with image_span(
            span_name,
            image__model=cfg.model,
            image__engine_id=engine_id,
            image__provider=cfg.provider,
            image__deployment=doc["deployment"],
            image__region=cfg.region,
            image__operation=op.operation,
            image__quality=quality,
            jagarupa__stage=op.stage,
            image__size_requested=size_plan.request.label(),
            image__reference_count=len(prepared.roles),
            image__masked=prepared.masked,
            image__fallback_from=run.image.get("fallbackFrom"),
            image__throttled=throttled > 0,
            jagarupa__attempt=attempts,
            jagarupa__tenant=ctx.tenant_id,
            jagarupa__run=run.run_id,
            jagarupa__engine=engine_id,
        ) as current:
            try:
                async for event in call(prepared.request):
                    if event.kind == "partial":
                        index = min(2, len(partial_refs))
                        ref = await self.blobs.put(
                            ctx,
                            partial_relative(run.run_id, gen_id, index),
                            event.data,
                            "image/png",
                        )
                        partial_refs.append(ref)
                        await run.emit(
                            "image.partial",
                            {
                                "generationId": gen_id,
                                "engineId": engine_id,
                                "index": index,
                                "ref": event_ref(ctx, ref),
                            },
                        )
                    else:
                        final = event
            except SafetyDiscarded as discarded:
                await self._discarded(ctx, run, doc, discarded.decision, size_plan.request)
                await self._drop_partials(ctx, partial_refs)
                set_image_attrs(current, image__safety_action="discarded")
                raise _Blocked("output", discarded.decision.worst_category) from None
            except ProviderError as err:
                await self._drop_partials(ctx, partial_refs)
                doc["endedAt"] = iso()
                if err.kind == "content_filter":
                    run.discarded += 1
                    doc["status"] = "discarded"
                    doc["safety"] = SafetyDecision(
                        required=caps.safety_required,
                        action="discarded",
                        source="builtin_filter" if err.stage == "output" else "content_safety",
                    ).as_doc()
                else:
                    doc["status"] = "failed"
                    doc["error"] = {"code": f"provider_{err.kind}"}
                await self.generations.update(ctx, doc)
                raise
            except (RunCancelled, RunFailed, asyncio.CancelledError):
                await self._drop_partials(ctx, partial_refs)
                raise
            except Exception as exc:
                if isinstance(exc, SafetyUnavailable):
                    await self._drop_partials(ctx, partial_refs)
                    doc.update(
                        status="failed", error={"code": "IMAGE_SAFETY_UNAVAILABLE"}, endedAt=iso()
                    )
                    await self.generations.update(ctx, doc)
                    raise
                # Unexpected adapter failure: never leave the record pending; retry as unavailable.
                logger.warning("image provider error %s on %s", type(exc).__name__, engine_id)
                await self._drop_partials(ctx, partial_refs)
                doc.update(status="failed", error={"code": "provider_unexpected"}, endedAt=iso())
                await self.generations.update(ctx, doc)
                raise ProviderError("unavailable") from exc
            finally:
                if progress is not None:
                    progress.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await progress
            if final is None:
                await self._drop_partials(ctx, partial_refs)
                doc.update(status="failed", error={"code": "provider_empty"}, endedAt=iso())
                await self.generations.update(ctx, doc)
                raise ProviderError("unavailable")
            doc["renderMs"] = int((self.clock() - render_start) * 1000)
            doc["partials"] = len(partial_refs)
            decision = final.safety or SafetyDecision(required=False, action="not_required")
            doc["safety"] = decision.as_doc()
            usage = final.usage or self.pricing.expected_usage(
                engine_id,
                _planned(op, quality, size_plan.request, len(prepared.roles)),
            )
            if final.usage is not None and final.usage.megapixels is None:
                usage.megapixels = size_plan.request.megapixels
            cost, credits = await self._charge(
                ctx, run, doc, usage, size_plan.request, len(prepared.roles)
            )
            if run.cancelled():
                # Cancelled while rendering: discard the output, keep the usage (FR-020).
                await self._drop_partials(ctx, partial_refs)
                doc.update(status="failed", error={"code": "cancelled"}, endedAt=iso())
                await self.generations.update(ctx, doc)
                raise RunCancelled(self._charged(run))
            result = await self._store(ctx, run, doc, final.data, op, decision)
            await self._drop_partials(ctx, partial_refs)
            set_image_attrs(
                current,
                image__size_delivered=f"{doc['delivered']['width']}x{doc['delivered']['height']}",
                image__cost_usd=round(cost, 6),
                image__safety_action=decision.action,
                gen_ai__usage__input_tokens=(usage.input_text_tokens or 0)
                + (usage.input_image_tokens or 0)
                if usage.source == "provider"
                else None,
                gen_ai__usage__output_tokens=usage.output_tokens
                if usage.source == "provider"
                else None,
            )
            record_cost(
                current,
                cost,
                "actual" if usage.source == "provider" else "estimate",
                engine=engine_id,
                deployment=doc["deployment"],
                tenant_id=ctx.tenant_id,
            )
            record_image_call(
                engine=engine_id,
                deployment=doc["deployment"],
                outcome="ok",
                eval_traffic=is_eval_tenant(ctx.tenant_id),
            )
        result.credits = credits
        result.cost_usd = cost
        result.dropped_references = prepared.dropped
        return result

    async def _discarded(
        self,
        ctx: TenantContext,
        run: RenderRun,
        doc: dict[str, Any],
        decision: SafetyDecision,
        request: Size,
    ) -> None:
        run.discarded += 1
        doc["safety"] = decision.as_doc()
        doc["status"] = "discarded"
        doc["endedAt"] = iso()
        usage = self.pricing.expected_usage(
            doc["engineId"],
            _planned_from_doc(doc, request),
        )
        await self._charge(ctx, run, doc, usage, request, doc["references"]["count"])
        await self.generations.update(ctx, doc)
        await self.audit.record(
            ctx,
            "image.safety_discarded",
            target=f"generation:{doc['id']}",
            after={
                "runId": run.run_id,
                "generationId": doc["id"],
                "engineId": doc["engineId"],
                "stage": doc["stage"],
                "categories": decision.categories,
            },
        )

    async def _store(
        self,
        ctx: TenantContext,
        run: RenderRun,
        doc: dict[str, Any],
        data: bytes,
        op: ImageOp,
        decision: SafetyDecision,
    ) -> ImageResult:
        from PIL import Image

        engine_id = doc["engineId"]
        gen_id = doc["id"]
        with image_span("jr.image.store", jagarupa__tenant=ctx.tenant_id, jagarupa__run=run.run_id):
            ext = image_format(data)
            mime = {"png": "image/png", "jpg": "image/jpeg", "webp": "image/webp"}[ext]
            raw = await self.blobs.put(ctx, raw_relative(run.run_id, gen_id, ext), data, mime)
            image = Image.open(io.BytesIO(data))
            image.load()
            delivered = Size(width=image.width, height=image.height)
            fit_plan = sizing.fit_plan(delivered, op.target.size)
            working_bytes = encode_working_copy(sizing.fit(image, fit_plan))
            working = await self.blobs.put(
                ctx, fit_relative(run.run_id, gen_id), working_bytes, "image/png"
            )
        requested = doc["requested"]
        doc["delivered"] = {"width": delivered.width, "height": delivered.height}
        doc["sizeMismatch"] = (delivered.width, delivered.height) != (
            requested["width"],
            requested["height"],
        )
        doc["fit"] = {
            "method": fit_plan.method,
            "upscalePct": fit_plan.upscale_pct,
            "soft": fit_plan.soft,
        }
        cfg = self.catalog.config(engine_id)
        provenance = summary(
            generation_id=gen_id,
            engine_id=engine_id,
            provider=cfg.provider,
            model=cfg.model,
            model_version=cfg.version,
            deployment=doc["deployment"],
            region=cfg.region,
            operation=doc["operation"],
            fallback_from=doc["fallbackFrom"],
            c2pa=c2pa_present(data),
            safety_action=decision.action,
            raw_ref=event_ref(ctx, raw),
            created_at=iso(),
        )
        doc.update(
            provenance=provenance, raw=raw, working=working, status="succeeded", endedAt=iso()
        )
        await self.generations.update(ctx, doc)
        if decision.action == "needs_review":
            await self.audit.record(
                ctx,
                "image.safety_flagged",
                target=f"generation:{gen_id}",
                after={
                    "runId": run.run_id,
                    "generationId": gen_id,
                    "engineId": engine_id,
                    "stage": doc["stage"],
                    "categories": decision.categories,
                },
            )
        await run.emit(
            "image.generated",
            {
                "generationId": gen_id,
                "engineId": engine_id,
                "stage": doc["stage"],
                "operation": doc["operation"],
                "quality": doc["quality"],
                "width": op.target.width,
                "height": op.target.height,
                "safetyAction": decision.action,
                "ref": event_ref(ctx, working),
                "costIdr": self.pricing.idr(doc["costUsd"]),
            },
        )
        return ImageResult(
            generation_id=gen_id,
            engine_id=engine_id,
            working_ref=working,
            raw_ref=raw,
            safety=decision,
            provenance=provenance,
            capabilities=self.catalog.capabilities(engine_id),
            fallback_from=doc["fallbackFrom"],
        )

    # Reads ----------------------------------------------------------------------------------

    async def list_generations(self, ctx: TenantContext, run_id: str) -> list[dict[str, Any]]:
        docs = await self.generations.list_for_run(ctx, run_id)
        return [
            {
                "generationId": d["id"],
                "engineId": d["engineId"],
                "fallbackFrom": d.get("fallbackFrom"),
                "stage": d["stage"],
                "operation": d["operation"],
                "quality": d["quality"],
                "target": {"width": d["target"]["width"], "height": d["target"]["height"]},
                "status": d["status"],
                "safetyAction": d["safety"]["action"],
                "c2paManifestPresent": bool((d.get("provenance") or {}).get("c2paManifestPresent")),
                "costIdr": self.pricing.idr(d.get("costUsd") or 0.0),
                "createdAt": d["createdAt"],
            }
            for d in docs
            if d.get("tenantId") == ctx.tenant_id
        ]

    async def generation_link(
        self, ctx: TenantContext, generation_id: str, variant: str, index: int | None
    ) -> str:
        doc = await self.generations.get(ctx, generation_id)
        if doc is None or doc.get("tenantId") != ctx.tenant_id:
            raise JrError("NOT_FOUND")
        if variant == "partial":
            relative = partial_relative(doc["runId"], generation_id, index or 0)
            from app.tenancy.blob_paths import resolve

            loc = resolve(ctx, CONTAINER, relative)
            ref: dict[str, str] | None = {"container": loc.container, "blob": loc.blob_name}
        else:
            ref = doc.get("raw" if variant == "raw" else "working")
        if not ref:
            raise JrError("NOT_FOUND")
        return await self.blobs.read_link(ctx, ref)


def _planned(op: ImageOp, quality: str, request: Size, refs: int):
    from app.images.pricing import PlannedOp

    return PlannedOp(op.stage, op.operation, quality, request, refs)


def _planned_from_doc(doc: dict[str, Any], request: Size):
    from app.images.pricing import PlannedOp

    return PlannedOp(
        doc["stage"], doc["operation"], doc["quality"], request, doc["references"]["count"]
    )
