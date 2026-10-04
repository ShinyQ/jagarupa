"""Run lifecycle endpoints (FR-038 to FR-045)."""

from typing import Annotated

from fastapi import APIRouter, Header, Path, Query

from app.api.deps import ServicesDep
from app.core.errors import error_body
from app.runs.models import CreateRunRequest, RunAccepted, RunList, RunView
from app.runs.sse import open_stream
from app.runs.summary import RunSummaries
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["runs"])

RunIdPath = Annotated[str, Path(pattern=r"^r-[0-9A-Za-z]{10,40}$")]
ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (402, 403, 404, 409, 410, 422, 429, 503)
}


@router.get("/runs", operation_id="listRuns", response_model=RunList)
async def list_runs(
    ctx: TenantCtx,
    services: ServicesDep,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> RunList:
    runs = await services.runs.list(ctx, limit)
    extras = await RunSummaries(services).for_runs(ctx, runs)
    return RunList(
        items=[
            r.view(services.runs.last_seq(r)).model_copy(update=extras.get(r.id, {})) for r in runs
        ]
    )


@router.post(
    "/runs",
    operation_id="createRun",
    status_code=202,
    response_model=RunAccepted,
    summary="Admission (tenant, permission, G1, credits, queue); returns 202 within 2 s. Kinds "
    "campaign (CampaignBrief v1) and campaign_replay (CampaignReplayInput) add brand, product, "
    "engine, estimate and claims checks before the reservation.",
    responses={k: ERRORS[k] for k in (402, 403, 404, 409, 422, 429, 503)},
)
async def create_run(body: CreateRunRequest, ctx: TenantCtx, services: ServicesDep) -> RunAccepted:
    return await services.runs.admit(ctx, body)


@router.get(
    "/runs/{runId}",
    operation_id="getRun",
    response_model=RunView,
    responses={404: ERRORS[404]},
)
async def get_run(runId: RunIdPath, ctx: TenantCtx, services: ServicesDep) -> RunView:  # noqa: N803
    run = await services.runs.get(ctx, runId)
    extras = await RunSummaries(services).for_runs(ctx, [run])
    return run.view(services.runs.last_seq(run)).model_copy(update=extras.get(run.id, {}))


@router.post(
    "/runs/{runId}/cancel",
    operation_id="cancelRun",
    status_code=202,
    response_model=RunView,
    responses={k: ERRORS[k] for k in (404, 409)},
)
async def cancel_run(runId: RunIdPath, ctx: TenantCtx, services: ServicesDep) -> RunView:  # noqa: N803
    run = await services.runs.cancel(ctx, runId)
    return run.view(services.runs.last_seq(run))


@router.get(
    "/runs/{runId}/events",
    operation_id="streamRunEvents",
    summary="Resumable SSE. Replays events with seq > Last-Event-ID, then live; ping every 15 s; "
    "closes at about 200 s (retry 1000) or after the terminal event.",
    responses={
        200: {
            "description": "text/event-stream; each message: id = seq, event = type, "
            "data = run-event.v1 envelope",
            "content": {"text/event-stream": {"schema": {"type": "string"}}},
        },
        404: ERRORS[404],
        410: ERRORS[410],
    },
)
async def stream_run_events(
    runId: RunIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
    last_event_id: Annotated[str | None, Header(alias="Last-Event-ID")] = None,
):
    settings = services.settings
    return await open_stream(
        services.runs,
        ctx,
        runId,
        last_event_id,
        max_seconds=settings.run_stream_max_seconds,
        ping_seconds=settings.run_stream_ping_seconds,
    )
