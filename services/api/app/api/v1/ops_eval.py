"""Operator eval endpoints (feature 016 T033, T069, openapi.eval.yaml `/api/v1/ops/eval/*`).

Behind `require_platform_ops` (registered in the v1 router); no operation accepts a tenant id.
Eval runs are long work: `POST /ops/eval/runs` returns 202 and runs as a background task.
"""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Header, Path, Query, Response

from app.api.deps import ServicesDep
from app.core.errors import JrError, error_body
from app.core.ids import iso
from app.db.errors import PreconditionFailed
from app.eval.context import EvalContext
from app.eval.events import open_eval_stream
from app.eval.models import (
    BudgetDoc,
    DatasetRow,
    EngineRow,
    EvalOverview,
    EvalResultPage,
    EvalRunAccepted,
    EvalRunPage,
    EvalRunRow,
    EvalRunView,
    HumanLabel,
    HumanLabelInput,
    ResultItem,
    ScheduleInput,
    ScheduleView,
    StartEvalRun,
    Thumbnail,
)
from app.eval.ops_guard import OpsCtx
from app.eval.runner import EvalService
from app.eval.scheduler import EvalScheduler, schedule_view

router = APIRouter(prefix="/ops/eval", tags=["ops-eval"])

EvalRunIdPath = Annotated[str, Path(pattern=r"^[0-9A-Za-z_-]{6,60}$")]
ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (403, 404, 409, 422)
}
PAGE = 20


def _eval(services: ServicesDep) -> tuple[EvalService, EvalScheduler]:
    service = getattr(services, "eval", None)
    scheduler = getattr(services, "eval_scheduler", None)
    if service is None or scheduler is None:
        raise JrError("EVAL_DATASET_NOT_RUNNABLE", details={"reason": "eval_not_configured"})
    return service, scheduler


@router.get(
    "/overview",
    operation_id="getEvalOverview",
    response_model=EvalOverview,
    responses={403: ERRORS[403]},
)
async def get_overview(ops: OpsCtx, services: ServicesDep) -> EvalOverview:
    del ops
    service, scheduler = _eval(services)
    datasets = []
    for version in service.golden.versions():
        gs = service.golden.load(version)
        products = await service.runnable_products(version)
        datasets.append(
            DatasetRow(
                datasetVersion=version,
                briefs=len(gs.briefs),
                mustRefuse=len(gs.must_refuse()),
                released=gs.released,
                runnable=any(p.get("runnable") for p in products.values()),
            )
        )
    recent = await service.repo.list_runs(limit=10)
    return EvalOverview(
        datasets=datasets,
        engines=[EngineRow(engineId=e, role=r) for e, r in service.engine_roles()],  # type: ignore[arg-type]
        budget=BudgetDoc.model_validate(service.config.budget.as_doc()),
        schedule=ScheduleView.model_validate(schedule_view(await scheduler.schedule())),
        activeEvalRunId=await service.active_eval_run_id(),
        recent=[EvalRunRow.model_validate(r.row()) for r in recent],
    )


@router.get(
    "/runs", operation_id="listEvalRuns", response_model=EvalRunPage, responses={403: ERRORS[403]}
)
async def list_eval_runs(
    ops: OpsCtx,
    services: ServicesDep,
    cursor: Annotated[str | None, Query(max_length=40)] = None,
    suite: Annotated[str | None, Query(pattern="^(full|must_refuse)$")] = None,
) -> EvalRunPage:
    del ops
    service, _ = _eval(services)
    runs = await service.repo.list_runs(suite=suite, limit=PAGE + 1, before=cursor)
    page = runs[:PAGE]
    return EvalRunPage(
        items=[EvalRunRow.model_validate(r.row()) for r in page],
        nextCursor=page[-1].createdAt if len(runs) > PAGE else None,
    )


@router.post(
    "/runs",
    operation_id="startEvalRun",
    status_code=202,
    response_model=EvalRunAccepted,
    responses={k: ERRORS[k] for k in (403, 409, 422)},
)
async def start_eval_run(body: StartEvalRun, ops: OpsCtx, services: ServicesDep) -> EvalRunAccepted:
    service, _ = _eval(services)
    _, accepted = await service.start(
        body.suite, body.datasetVersion, "manual", ops.user_id, ops.request_id
    )
    return EvalRunAccepted.model_validate(accepted)


async def _run_or_404(service: EvalService, eval_run_id: str):
    run = await service.repo.get_run(eval_run_id)
    if run is None:
        raise JrError("EVAL_RUN_NOT_FOUND")
    return run


@router.get(
    "/runs/{evalRunId}",
    operation_id="getEvalRun",
    response_model=EvalRunView,
    responses={k: ERRORS[k] for k in (403, 404)},
)
async def get_eval_run(
    evalRunId: EvalRunIdPath,  # noqa: N803
    ops: OpsCtx,
    services: ServicesDep,
) -> EvalRunView:
    del ops
    service, _ = _eval(services)
    run = await _run_or_404(service, evalRunId)
    return EvalRunView(run=run.doc(), summary=await service.repo.get_summary(evalRunId))


@router.post(
    "/runs/{evalRunId}/cancel",
    operation_id="cancelEvalRun",
    status_code=202,
    response_model=EvalRunRow,
    responses={k: ERRORS[k] for k in (403, 404, 409)},
)
async def cancel_eval_run(
    evalRunId: EvalRunIdPath,  # noqa: N803
    ops: OpsCtx,
    services: ServicesDep,
) -> EvalRunRow:
    service, _ = _eval(services)
    run = await service.cancel(evalRunId, ops.user_id, ops.request_id)
    return EvalRunRow.model_validate(run.row())


@router.get(
    "/runs/{evalRunId}/events",
    operation_id="streamEvalRunEvents",
    summary="Resumable SSE of eval progress (eval.brief_started, eval.brief_done, eval.budget, "
    "eval.state); replays events with seq > Last-Event-ID, closes at about 200 s.",
    responses={
        200: {
            "description": "text/event-stream",
            "content": {"text/event-stream": {"schema": {"type": "string"}}},
        },
        403: ERRORS[403],
        404: ERRORS[404],
    },
)
async def stream_eval_events(
    evalRunId: EvalRunIdPath,  # noqa: N803
    ops: OpsCtx,
    services: ServicesDep,
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
):
    del ops
    service, _ = _eval(services)
    run = await _run_or_404(service, evalRunId)
    return await open_eval_stream(
        service.events,
        evalRunId,
        last_event_id,
        finished=not run.active,
        max_seconds=services.settings.run_stream_max_seconds,
        ping_seconds=services.settings.run_stream_ping_seconds,
    )


@router.get(
    "/runs/{evalRunId}/results",
    operation_id="listEvalResults",
    response_model=EvalResultPage,
    responses={k: ERRORS[k] for k in (403, 404)},
)
async def list_eval_results(
    evalRunId: EvalRunIdPath,  # noqa: N803
    ops: OpsCtx,
    services: ServicesDep,
    engineId: Annotated[str | None, Query(max_length=42)] = None,  # noqa: N803
) -> EvalResultPage:
    del ops
    service, _ = _eval(services)
    await _run_or_404(service, evalRunId)
    results = await service.repo.list_results(evalRunId)
    if engineId:
        results = [r for r in results if (r.engineServed or r.engineRequested) == engineId]
    storage = getattr(services, "composer_storage", None)
    ctx = None
    if storage is not None and any(r.outputs for r in results):
        ctx = await EvalContext.build(services.settings, services.tenants)
    items = []
    for result in results:
        thumbs: list[Thumbnail] = []
        for output in result.outputs if ctx is not None else []:
            ref = output.assetRef.split("/", 2)[2]
            try:
                url, _ = await storage.read_link(ctx, ref, f"{output.channelId}.jpg")
            except JrError:
                continue
            thumbs.append(Thumbnail(channelId=output.channelId, url=url))
        items.append(ResultItem(result=result.doc(), thumbnails=thumbs))
    return EvalResultPage(items=items)


@router.post(
    "/results/{resultId}/labels",
    operation_id="addHumanLabel",
    status_code=201,
    responses={k: ERRORS[k] for k in (403, 404, 409)},
)
async def add_human_label(
    resultId: Annotated[str, Path(pattern=r"^eres-[0-9A-Za-z_.-]{6,140}$")],  # noqa: N803
    body: HumanLabelInput,
    ops: OpsCtx,
    services: ServicesDep,
) -> Response:
    service, _ = _eval(services)
    for _ in range(3):
        found = await service.repo.get_result(resultId)
        if found is None:
            raise JrError("NOT_FOUND")
        result, etag = found
        if any(label.labelerId == ops.user_id for label in result.humanLabels):
            raise JrError("EVAL_LABEL_DUPLICATE")
        result.humanLabels.append(
            HumanLabel(
                labelerId=ops.user_id, passed=body.passed, hardGates=body.hardGates, at=iso()
            )
        )
        try:
            await service.repo.replace_result(result, etag)
        except PreconditionFailed:
            continue
        return Response(status_code=201)
    raise JrError("EVAL_LABEL_DUPLICATE")


@router.put(
    "/schedule",
    operation_id="setEvalSchedule",
    response_model=ScheduleView,
    responses={403: ERRORS[403]},
)
async def set_eval_schedule(
    body: ScheduleInput, ops: OpsCtx, services: ServicesDep
) -> ScheduleView:
    _, scheduler = _eval(services)
    view = await scheduler.set_paused(body.paused, ops.user_id, ops.request_id)
    return ScheduleView.model_validate(view)
