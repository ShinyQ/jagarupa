"""Library ingest workflow (T017, T033; research R3): one Microsoft Agent Framework workflow per
run.

Graph: `prepare` -> fan-out to one `asset_<n>` executor per asset (bounded by
`concurrency.assetsPerRun`) -> fan-in `cluster` -> `index` -> `finalize`. Per asset: normalize,
safety, metrics, verbalize, embed (image, text), segment, finalize quality, dedupe. A failing
asset is marked `failed` and the run continues. Executors yield `RunEventOut` intermediate
outputs which `run_ingest` maps onto the 001 run events (`library.asset_processed` once per
asset, `run.progress` for batch steps); the terminal reason is `all_processed` or `partial`.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Never

from agent_framework import Executor, WorkflowBuilder, WorkflowContext, handler

from app.core.ids import iso
from app.library.ai.limits import configure_model_calls
from app.library.lifecycle import fail_interrupted
from app.library.models import IngestUsage, LibraryIngestInput
from app.library.pipeline import cluster as cluster_step
from app.library.pipeline import dedupe as dedupe_step
from app.library.pipeline import embed as embed_step
from app.library.pipeline import index as index_step
from app.library.pipeline import metrics, normalize, safety, segment, verbalize
from app.library.pipeline.state import AssetFailed, AssetWork, RunState, event_data, save
from app.library.ports import LibraryDeps
from app.library.telemetry import library_span, record_usage
from app.runs.kinds.base import ExecutionContext, KindResult, RunCancelled

logger = logging.getLogger(__name__)
MAX_LINEAGE_RUNS = 20
ASSET_EVENT = "library.asset_processed"


# Workflow messages ---------------------------------------------------------------------------


@dataclass
class IngestStart:
    asset_ids: list[str]


@dataclass
class Prepared:
    count: int


@dataclass
class AssetDone:
    asset_id: str | None


@dataclass
class Clustered:
    products: int


@dataclass
class Indexed:
    upserted: int


@dataclass
class RunEventOut:
    """Workflow intermediate output mapped to a run event by `run_ingest`."""

    type: str
    data: dict[str, Any]


@dataclass
class IngestSummary:
    processed: int
    failed: int
    products: int
    duplicates: int
    usage: dict[str, int] = field(default_factory=dict)


def _progress(step: str, percent: int, **params: Any) -> RunEventOut:
    data: dict[str, Any] = {
        "step": f"library.{step}",
        "messageKey": f"library.progress.{step}",
        "percent": max(0, min(100, int(percent))),
    }
    clean = {k: v for k, v in params.items() if isinstance(v, str | int | float | bool)}
    if clean:
        data["params"] = clean
    return RunEventOut("run.progress", data)


def _asset_event(state: RunState, work: AssetWork) -> RunEventOut:
    work.emitted = True
    return RunEventOut(ASSET_EVENT, event_data(state, work, 0))


# Per-asset pipeline --------------------------------------------------------------------------


async def _start(state: RunState, work: AssetWork) -> None:
    asset = work.asset
    work.was_duplicate = not asset.duplicate.isPrimary and bool(asset.duplicate.primaryId)
    asset.status = "processing"
    asset.failure = None
    runs = [r for r in asset.lineage.runIds if r != state.run_id] + [state.run_id]
    asset.lineage.runIds = runs[-MAX_LINEAGE_RUNS:]
    await save(state.deps, state.ctx, work)


async def _steps(state: RunState, work: AssetWork) -> None:
    deps, ctx, run_id = state.deps, state.ctx, state.run_id
    config = deps.config

    def step(name: str):
        return library_span(f"step.{name}", ctx, run_id=run_id, step=name)

    with step("normalize"):
        await normalize.normalize(deps, ctx, work)
    with step("safety") as current:
        status = await safety.screen(deps, ctx, work, state.sleep)
        record_usage(current, IngestUsage(safetyCalls=work.usage.safetyCalls))
    if status == "quarantined":
        return
    with step("metrics"):
        metrics.measure(config, work)
    with step("verbalize") as current:
        await verbalize.verbalize(deps, work, state.user)
        models = work.asset.models
        deployment = models.verbalizerDeployment if models else None
        record_usage(current, work.usage, deployment=deployment)
    with step("embed"):
        await asyncio.gather(embed_step.embed_image(deps, work), embed_step.embed_text(deps, work))
    with step("segment"):
        await segment.segment(deps, ctx, work, config)
    metrics.finalize_quality(config, work)
    work.asset.status = "needs_review" if work.asset.safety.status == "needs_review" else "ready"
    with step("dedupe"):
        async with state.dedupe_lock:
            await dedupe_step.dedupe(state, work)


async def _promote_after_quarantine(
    state: RunState, work: AssetWork, group_id: str, sku_id: str | None
) -> None:
    """A quarantined primary leaves its duplicate group; the next best member takes over."""
    from app.library.service import LibraryService

    try:
        await LibraryService(state.deps, None).promote_next(
            state.ctx, group_id, exclude=work.id, carry_sku=sku_id
        )
    except Exception:  # noqa: BLE001 - duplicates stay hidden until the next override
        logger.exception("promotion after quarantine of %s failed", work.id)


async def process_asset(state: RunState, work: AssetWork) -> None:
    await _start(state, work)
    if work.skipped:
        return
    group_id = work.asset.duplicate.groupId if work.asset.duplicate.isPrimary else None
    with library_span("asset", state.ctx, run_id=state.run_id, assets=1) as current:
        try:
            await _steps(state, work)
        except AssetFailed as exc:
            work.fail(exc.code, exc.step)
        except Exception:  # noqa: BLE001 - one asset never fails the run
            logger.exception("library asset %s failed", work.id)
            work.fail("internal_error", "pipeline")
        record_usage(current, work.usage)
    state.usage.add(work.usage)
    work.image = None
    work.working_jpeg = None
    if work.terminal_early:
        work.asset.processedAt = iso()
    promote = group_id is not None and work.asset.status == "quarantined"
    if promote:
        work.asset.duplicate.groupId = None
    await save(state.deps, state.ctx, work)
    if promote and not work.skipped:
        await _promote_after_quarantine(state, work, group_id, work.asset.skuClusterId)


# Executors -----------------------------------------------------------------------------------


class PrepareExecutor(Executor):
    def __init__(self, state: RunState) -> None:
        super().__init__(id="prepare")
        self.state = state

    @handler
    async def prepare(self, msg: IngestStart, ctx: WorkflowContext[Prepared, RunEventOut]) -> None:
        state = self.state
        await ctx.yield_output(_progress("normalize", 0, total=state.total))
        with library_span("prepare", state.ctx, run_id=state.run_id, assets=state.total):
            loaded = await state.deps.repo.get_assets(state.ctx, msg.asset_ids)
            by_id = {asset.id: (asset, etag) for asset, etag in loaded}
            for asset_id in msg.asset_ids:
                got = by_id.get(asset_id)
                if got is None:
                    continue
                asset, etag = got
                work = AssetWork(asset=asset, etag=etag)
                if asset.status in ("deleted", "quarantined"):
                    work.skipped = True
                state.works[asset_id] = work
        await ctx.send_message(Prepared(count=len(state.works)))


class AssetExecutor(Executor):
    def __init__(self, state: RunState, index: int, limit: asyncio.Semaphore) -> None:
        super().__init__(id=f"asset_{index}")
        self.state = state
        self.index = index
        self.limit = limit

    @handler
    async def run_asset(self, msg: Prepared, ctx: WorkflowContext[AssetDone, RunEventOut]) -> None:
        state = self.state
        if self.index >= len(state.order):
            await ctx.send_message(AssetDone(asset_id=None))
            return
        asset_id = state.order[self.index]
        work = state.works.get(asset_id)
        if work is not None and not work.skipped:
            async with self.limit:
                if state.cancelled():
                    work.skipped = True
                else:
                    await process_asset(state, work)
            if work.terminal_early and not work.skipped:
                await ctx.yield_output(_asset_event(state, work))
        async with state.progress_lock:
            state.finished += 1
            percent = 5 + 75 * state.finished // max(1, state.total)
            await ctx.yield_output(
                _progress("assets", percent, processed=state.finished, total=state.total)
            )
        await ctx.send_message(AssetDone(asset_id=asset_id))


class ClusterExecutor(Executor):
    def __init__(self, state: RunState) -> None:
        super().__init__(id="cluster")
        self.state = state

    @handler
    async def cluster(
        self, msgs: list[AssetDone], ctx: WorkflowContext[Clustered, RunEventOut]
    ) -> None:
        state = self.state
        live = [
            w
            for w in (state.works.get(i) for i in state.order)
            if w is not None and not w.skipped and w.asset.status != "processing"
        ]
        with library_span("cluster", state.ctx, run_id=state.run_id, assets=len(msgs)):
            try:
                await cluster_step.assign_clusters(state)
            except Exception:  # noqa: BLE001 - products can be regrouped by re-ingest
                logger.exception("library clustering failed")
            now = iso()
            for work in live:
                if not work.terminal_early:
                    work.asset.processedAt = now
                await save(state.deps, state.ctx, work)
            try:
                await cluster_step.refresh_clusters(state)
            except Exception:  # noqa: BLE001 - counts refresh on the next membership change
                logger.exception("library cluster refresh failed")
        live = [w for w in live if not w.skipped]
        products = len({w.asset.skuClusterId for w in live if w.asset.skuClusterId})
        duplicates = sum(1 for w in live if w.asset.status == "duplicate")
        await ctx.yield_output(_progress("cluster", 85, products=products, duplicates=duplicates))
        for work in live:
            if not work.emitted:
                await ctx.yield_output(_asset_event(state, work))
        await ctx.send_message(Clustered(products=products))


class IndexExecutor(Executor):
    def __init__(self, state: RunState) -> None:
        super().__init__(id="index")
        self.state = state

    @handler
    async def index(self, msg: Clustered, ctx: WorkflowContext[Indexed, RunEventOut]) -> None:
        state = self.state
        with library_span("index", state.ctx, run_id=state.run_id, assets=len(state.works)):
            upserted, _ = await index_step.push_index(state)
            for work in state.works.values():
                if not work.skipped and work.asset.status != "processing":
                    await save(state.deps, state.ctx, work)
        await ctx.yield_output(_progress("index", 95, assets=upserted))
        await ctx.send_message(Indexed(upserted=upserted))


class FinalizeExecutor(Executor):
    def __init__(self, state: RunState) -> None:
        super().__init__(id="finalize")
        self.state = state

    @handler
    async def finalize(self, msg: Indexed, ctx: WorkflowContext[Never, IngestSummary]) -> None:
        state = self.state
        done = [w for w in state.works.values() if not w.skipped and w.emitted]
        await ctx.yield_output(
            IngestSummary(
                processed=len(done),
                failed=sum(1 for w in done if w.asset.status == "failed"),
                products=len({w.asset.skuClusterId for w in done if w.asset.skuClusterId}),
                duplicates=sum(1 for w in done if w.asset.status == "duplicate"),
                usage=state.usage.model_dump(),
            )
        )


def build_workflow(state: RunState, asset_count: int):
    """Agent Framework graph for one run: prepare -> assets (fan-out) -> cluster (fan-in) ->
    index -> finalize. Fan-out and fan-in groups need two targets, so a single-asset run gets
    one idle extra asset executor."""
    limit = asyncio.Semaphore(state.deps.config.concurrency.assetsPerRun)
    prepare = PrepareExecutor(state)
    assets = [AssetExecutor(state, n, limit) for n in range(max(2, asset_count))]
    cluster = ClusterExecutor(state)
    index = IndexExecutor(state)
    finalize = FinalizeExecutor(state)
    return (
        WorkflowBuilder(
            start_executor=prepare,
            name="library_ingest",
            description="JagaRupa library ingest (feature 003)",
            output_from=[finalize],
            intermediate_output_from="all_other",
        )
        .add_fan_out_edges(prepare, assets)
        .add_fan_in_edges(assets, cluster)
        .add_edge(cluster, index)
        .add_edge(index, finalize)
        .build()
    )


async def run_ingest(
    deps: LibraryDeps, run: ExecutionContext, data: LibraryIngestInput
) -> KindResult:
    configure_model_calls(deps.config.concurrency.modelCalls)
    asset_ids = list(dict.fromkeys(data.assetIds))
    state = RunState(
        deps=deps,
        ctx=run.ctx,
        run_id=run.run_id,
        total=len(asset_ids),
        sleep=run.sleep,
        cancelled=run.cancelled,
        order=asset_ids,
    )
    summary: IngestSummary | None = None
    try:
        workflow = build_workflow(state, len(asset_ids))
        with library_span("ingest", run.ctx, run_id=run.run_id, assets=len(asset_ids)) as current:
            async for event in workflow.run(IngestStart(asset_ids=asset_ids), stream=True):
                if event.type == "intermediate" and isinstance(event.data, RunEventOut):
                    payload = dict(event.data.data)
                    if event.data.type == ASSET_EVENT:
                        state.processed += 1
                        payload["processed"] = min(state.processed, state.total)
                    await run.emit(event.data.type, payload)
                elif event.type == "output" and isinstance(event.data, IngestSummary):
                    summary = event.data
            record_usage(current, state.usage)
    finally:
        # Cancel, crash or shutdown: nothing of this run may stay uploaded / processing.
        try:
            await fail_interrupted(deps.repo, run.ctx, asset_ids, run.run_id)
        except Exception:  # noqa: BLE001 - the reconciler retries
            logger.exception("could not mark interrupted assets of run %s", run.run_id)
    if run.cancelled():
        raise RunCancelled(0)
    if summary is None:
        raise RuntimeError("library ingest workflow produced no summary")
    return KindResult(
        actual_credits=0,
        result={
            "processed": summary.processed,
            "failed": summary.failed,
            "products": summary.products,
            "duplicates": summary.duplicates,
            "usage": summary.usage,
        },
        reason="partial" if summary.failed else "all_processed",
    )
