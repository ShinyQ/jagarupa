"""Campaign planner endpoints (feature 014, contracts/openapi.planner.yaml). Thin: every operation
calls the planner facade; tenant only from the verified caller context; plan mutations need
`If-Match` with the plan etag (412 `PLAN_STALE`)."""

from __future__ import annotations

from enum import IntEnum
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Header, Path, Query, Response

from app.api.deps import ServicesDep
from app.core.errors import JrError, error_body
from app.planner.models import (
    CalendarView,
    ConfirmRequest,
    CustomMoment,
    CustomMomentList,
    Plan,
    PlanCreate,
    PlanEstimate,
    PlanList,
    PlannerSettings,
    PlanPatch,
    SeriesCheck,
)
from app.tenancy.context import TenantCtx

router = APIRouter(prefix="/planner", tags=["planner"])

PlanIdPath = Annotated[str, Path(pattern=r"^pl-[0-9A-Za-z]{10,40}$")]
ItemIdPath = Annotated[str, Path(pattern=r"^pi-[0-9A-Za-z]{10,40}$")]
CustomIdPath = Annotated[str, Path(pattern=r"^cm-[0-9A-Za-z]{10,40}$")]
IfMatch = Annotated[str, Header(alias="If-Match", max_length=100)]
IfMatchOptional = Annotated[str | None, Header(alias="If-Match", max_length=100)]


class CalendarMonths(IntEnum):
    month = 1
    quarter = 3


ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (402, 403, 404, 409, 412, 422, 503)
}


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return {c: ERRORS[c] for c in codes}


def _planner(services: Any) -> Any:
    planner = getattr(services, "planner", None)
    if planner is None:
        raise JrError("INTERNAL_ERROR", "The campaign planner is not configured.")
    return planner


# Calendar and settings -----------------------------------------------------------------------


@router.get(
    "/calendar",
    operation_id="getPlannerCalendar",
    response_model=CalendarView,
    response_model_exclude_none=True,
    summary="Resolved moment occurrences for a month or quarter in the tenant time zone.",
    responses=_errors(422),
)
async def get_calendar(
    ctx: TenantCtx,
    services: ServicesDep,
    from_: Annotated[str | None, Query(alias="from", pattern=r"^[0-9]{4}-(0[1-9]|1[0-2])$")] = None,
    months: Annotated[CalendarMonths, Query()] = CalendarMonths.month,
) -> dict:
    return await _planner(services).settings.calendar(ctx, from_, int(months))


@router.get(
    "/settings",
    operation_id="getPlannerSettings",
    response_model=PlannerSettings,
    response_model_exclude_none=True,
)
async def get_settings(ctx: TenantCtx, services: ServicesDep) -> dict:
    return await _planner(services).settings.get_settings(ctx)


@router.put(
    "/settings",
    operation_id="putPlannerSettings",
    response_model=PlannerSettings,
    response_model_exclude_none=True,
    responses=_errors(403, 412, 422),
)
async def put_settings(
    body: PlannerSettings, ctx: TenantCtx, services: ServicesDep, if_match: IfMatchOptional = None
) -> dict:
    return await _planner(services).settings.put_settings(ctx, body, if_match)


@router.get(
    "/custom-moments",
    operation_id="listCustomMoments",
    response_model=CustomMomentList,
    response_model_exclude_none=True,
)
async def list_custom(ctx: TenantCtx, services: ServicesDep) -> dict:
    return await _planner(services).settings.list_custom(ctx)


@router.post(
    "/custom-moments",
    operation_id="createCustomMoment",
    status_code=201,
    response_model=CustomMoment,
    response_model_exclude_none=True,
    responses=_errors(403, 409, 422),
)
async def create_custom(body: CustomMoment, ctx: TenantCtx, services: ServicesDep) -> dict:
    return await _planner(services).settings.create_custom(ctx, body)


@router.put(
    "/custom-moments/{customMomentId}",
    operation_id="updateCustomMoment",
    response_model=CustomMoment,
    response_model_exclude_none=True,
    responses=_errors(403, 404, 409, 422),
)
async def update_custom(
    customMomentId: CustomIdPath,  # noqa: N803
    body: CustomMoment,
    ctx: TenantCtx,
    services: ServicesDep,
) -> dict:
    return await _planner(services).settings.update_custom(ctx, customMomentId, body)


@router.delete(
    "/custom-moments/{customMomentId}",
    operation_id="deleteCustomMoment",
    status_code=204,
    response_class=Response,
    responses={204: {"description": "Deleted"}, **_errors(403, 404, 409)},
)
async def delete_custom(
    customMomentId: CustomIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
) -> Response:
    await _planner(services).settings.delete_custom(ctx, customMomentId)
    return Response(status_code=204)


# Plans ---------------------------------------------------------------------------------------


@router.get(
    "/plans",
    operation_id="listPlans",
    response_model=PlanList,
    response_model_exclude_none=True,
)
async def list_plans(
    ctx: TenantCtx,
    services: ServicesDep,
    state: Annotated[Literal["draft", "active", "completed", "cancelled"] | None, Query()] = None,
) -> dict:
    return await _planner(services).plans.list(ctx, state)


@router.post(
    "/plans",
    operation_id="createPlan",
    status_code=201,
    response_model=Plan,
    response_model_exclude_none=True,
    summary="Create a draft plan with one item per occurrence and product (max 24; demo 3).",
    responses=_errors(404, 409, 422),
)
async def create_plan(body: PlanCreate, ctx: TenantCtx, services: ServicesDep) -> dict:
    return await _planner(services).plans.create(ctx, body)


@router.get(
    "/plans/{planId}",
    operation_id="getPlan",
    response_model=Plan,
    response_model_exclude_none=True,
    summary="Plan with item states reconciled from runs and approvals and totals from the ledger.",
    responses=_errors(404),
)
async def get_plan(planId: PlanIdPath, ctx: TenantCtx, services: ServicesDep) -> dict:  # noqa: N803
    return await _planner(services).plans.get(ctx, planId)


@router.patch(
    "/plans/{planId}",
    operation_id="patchPlan",
    response_model=Plan,
    response_model_exclude_none=True,
    responses=_errors(404, 409, 412, 422),
)
async def patch_plan(
    planId: PlanIdPath,  # noqa: N803
    body: PlanPatch,
    ctx: TenantCtx,
    services: ServicesDep,
    if_match: IfMatch,
) -> dict:
    return await _planner(services).plans.patch(ctx, planId, if_match, body)


@router.delete(
    "/plans/{planId}",
    operation_id="deleteDraftPlan",
    status_code=204,
    response_class=Response,
    responses={204: {"description": "Deleted (drafts only)"}, **_errors(404, 409, 412)},
)
async def delete_plan(
    planId: PlanIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
    if_match: IfMatch,
) -> Response:
    await _planner(services).plans.delete_draft(ctx, planId, if_match)
    return Response(status_code=204)


@router.post(
    "/plans/{planId}/estimate",
    operation_id="estimatePlan",
    response_model=PlanEstimate,
    response_model_exclude_none=True,
    summary="Per-item and total estimate (005/006 semantics, N = 1, plan engine) and coverage.",
    responses=_errors(404, 503),
)
async def estimate_plan(planId: PlanIdPath, ctx: TenantCtx, services: ServicesDep) -> dict:  # noqa: N803
    return await _planner(services).plans.estimate(ctx, planId)


@router.post(
    "/plans/{planId}/precheck",
    operation_id="precheckPlan",
    response_model=Plan,
    response_model_exclude_none=True,
    summary="G1 input gate and rules pre-check for every draft or changed item.",
    responses=_errors(404, 412, 503),
)
async def precheck_plan(
    planId: PlanIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
    if_match: IfMatch,
) -> dict:
    return await _planner(services).plans.precheck(ctx, planId, if_match)


@router.post(
    "/plans/{planId}/confirm",
    operation_id="confirmPlan",
    response_model=Plan,
    response_model_exclude_none=True,
    summary="Confirm a draft plan or newly added draft items. No credits reserved, no runs.",
    responses=_errors(402, 404, 409, 412, 422),
)
async def confirm_plan(
    planId: PlanIdPath,  # noqa: N803
    body: ConfirmRequest,
    ctx: TenantCtx,
    services: ServicesDep,
    if_match: IfMatch,
) -> dict:
    return await _planner(services).plans.confirm(ctx, planId, if_match, body.estimateKey)


@router.post(
    "/plans/{planId}/cancel",
    operation_id="cancelPlan",
    response_model=Plan,
    response_model_exclude_none=True,
    summary="Cancel unstarted items and queued or running item runs; the plan becomes read-only.",
    responses=_errors(404, 409, 412),
)
async def cancel_plan(
    planId: PlanIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
    if_match: IfMatch,
) -> dict:
    return await _planner(services).plans.cancel(ctx, planId, if_match)


@router.post(
    "/plans/{planId}/items/{itemId}/start-now",
    operation_id="startPlanItemNow",
    response_model=Plan,
    response_model_exclude_none=True,
    summary="Make an item eligible immediately (next dispatch cycle, still one per tenant).",
    responses=_errors(404, 409, 412),
)
async def start_now(
    planId: PlanIdPath,  # noqa: N803
    itemId: ItemIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
    if_match: IfMatch,
) -> dict:
    return await _planner(services).plans.start_now(ctx, planId, itemId, if_match)


@router.post(
    "/plans/{planId}/items/{itemId}/cancel",
    operation_id="cancelPlanItem",
    response_model=Plan,
    response_model_exclude_none=True,
    responses=_errors(404, 409, 412),
)
async def cancel_item(
    planId: PlanIdPath,  # noqa: N803
    itemId: ItemIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
    if_match: IfMatch,
) -> dict:
    return await _planner(services).plans.cancel_item(ctx, planId, itemId, if_match)


@router.post(
    "/plans/{planId}/items/{itemId}/retry",
    operation_id="retryPlanItem",
    response_model=Plan,
    response_model_exclude_none=True,
    summary='"Buat ulang": new attempt with a re-confirmed estimate; previous attempts kept.',
    responses=_errors(404, 409, 412),
)
async def retry_item(
    planId: PlanIdPath,  # noqa: N803
    itemId: ItemIdPath,  # noqa: N803
    body: ConfirmRequest,
    ctx: TenantCtx,
    services: ServicesDep,
    if_match: IfMatch,
) -> dict:
    return await _planner(services).plans.retry(ctx, planId, itemId, if_match, body.estimateKey)


@router.get(
    "/plans/{planId}/series-check",
    operation_id="getPlanSeriesCheck",
    response_model=SeriesCheck,
    summary="Advisory code-only series consistency score and near-duplicate pairs.",
    responses=_errors(404),
)
async def series_check(planId: PlanIdPath, ctx: TenantCtx, services: ServicesDep) -> dict:  # noqa: N803
    return await _planner(services).series.check(ctx, planId)
