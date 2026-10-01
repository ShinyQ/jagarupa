"""Brand health dashboard, operator operations (feature 013, research R9).

Platform operators only (`require_platform_ops`): header flag from the signed web session, not a
demo session, user on the api allowlist. Never accepts a tenant id; aggregates only; every view
and export is audited in the `_platform` audit partition.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Query

from app.api.deps import ServicesDep
from app.api.v1.brand_health import ERRORS, EngineQ, FromQ, PageQ, PageSizeQ, RefreshQ, ToQ
from app.core.errors import JrError, error_body
from app.health.models import ExportDataset, OperatorHealthSnapshot, OperatorTenantPage
from app.health.ops import OpsCtx

router = APIRouter(tags=["brand-health-ops"])

FORBIDDEN = {
    "description": "Error (001 envelope)",
    "content": {"application/json": {"example": error_body("OPS_FORBIDDEN", "")}},
}
PlanQ = Annotated[
    str | None,
    Query(
        description="Optional filter on the tenant plan (for example free or demo)",
        json_schema_extra={"pattern": r"^[a-z0-9_-]{2,30}$"},
    ),
]
SortQ = Annotated[
    Literal["mtdUsd", "runs", "finalCompliance", "safetyEvents", "lastActivityAt"], Query()
]


def ops_service(services: Any) -> Any:
    ops = getattr(services, "ops_health", None)
    if ops is None:
        raise JrError("INTERNAL_ERROR", "Brand health is not configured.")
    return ops


@router.get(
    "/ops/brand-health",
    operation_id="getOperatorHealth",
    response_model=OperatorHealthSnapshot,
    responses={403: FORBIDDEN, 422: ERRORS[422], 503: ERRORS[503]},
)
async def get_operator_health(
    ops: OpsCtx,
    services: ServicesDep,
    from_: FromQ = None,
    to: ToQ = None,
    plan: PlanQ = None,
    engine_id: EngineQ = None,
    refresh: RefreshQ = False,
) -> OperatorHealthSnapshot:
    """Platform metrics, budget status, engine quota usage, eval tile. Aggregates only."""
    service = ops_service(services)
    query = service.parse(from_, to, engine_id, plan)
    return await service.overview(ops, query, force=refresh)


@router.get(
    "/ops/brand-health/tenants",
    operation_id="listOperatorTenantHealth",
    response_model=OperatorTenantPage,
    responses={403: FORBIDDEN, 422: ERRORS[422]},
)
async def list_operator_tenant_health(
    ops: OpsCtx,
    services: ServicesDep,
    from_: FromQ = None,
    to: ToQ = None,
    plan: PlanQ = None,
    sort: SortQ = "mtdUsd",
    page: PageQ = 1,
    page_size: PageSizeQ = 20,
) -> OperatorTenantPage:
    """Aggregate row per tenant, sortable and paginated."""
    service = ops_service(services)
    query = service.parse(from_, to, None, plan)
    return await service.tenants(ops, query, sort, page, page_size)


@router.get(
    "/ops/brand-health/export",
    operation_id="getOperatorHealthExportDataset",
    response_model=ExportDataset,
    responses={403: FORBIDDEN, 422: ERRORS[422]},
)
async def get_operator_health_export(
    ops: OpsCtx,
    services: ServicesDep,
    format: Annotated[Literal["csv", "xlsx", "pdf"], Query()],
    from_: FromQ = None,
    to: ToQ = None,
    plan: PlanQ = None,
) -> ExportDataset:
    """Sheet data for the operator view (platform, tenants, engines, budget)."""
    service = ops_service(services)
    query = service.parse(from_, to, None, plan)
    return await service.export_dataset(ops, query, format)
