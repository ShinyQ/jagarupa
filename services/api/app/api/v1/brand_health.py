"""Brand health dashboard, tenant operations (feature 013, contracts/health, openapi.health.yaml).

Thin: tenant only from the verified caller context (`TenantCtx`); every operation is a GET and
read-only (allowed for demo sessions); the export writes one `health.exported` audit entry.
Filter ids are validated by the service so malformed ids answer `HEALTH_FILTER_INVALID` and
another tenant's brand answers `BRAND_NOT_FOUND`.
"""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Query

from app.api.deps import ServicesDep
from app.core.errors import JrError, error_body
from app.health.models import (
    EngineBreakdown,
    EvalTile,
    ExportDataset,
    HealthFilterOptions,
    OccurrencePage,
    RulePage,
    SellerHealthCard,
    TenantHealthSnapshot,
)
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["brand-health"])

ERRORS: dict[int | str, dict[str, Any]] = {
    code: {
        "description": "Error (001 envelope)",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (404, 422, 503)
}

FromQ = Annotated[
    str | None,
    Query(
        alias="from",
        description="Inclusive Asia/Jakarta day; default today minus 29 days",
        json_schema_extra={"format": "date"},
    ),
]
ToQ = Annotated[
    str | None,
    Query(
        description="Inclusive Asia/Jakarta day; default today; span at most 90 days",
        json_schema_extra={"format": "date"},
    ),
]
BrandQ = Annotated[
    str | None, Query(alias="brandId", json_schema_extra={"pattern": r"^b-[0-9A-Za-z]{10,40}$"})
]
ChannelQ = Annotated[
    str | None, Query(alias="channelId", json_schema_extra={"pattern": r"^[a-z0-9_]{2,40}$"})
]
EngineQ = Annotated[
    str | None, Query(alias="engineId", json_schema_extra={"pattern": r"^[A-Za-z0-9._-]{2,60}$"})
]
RefreshQ = Annotated[
    bool,
    Query(description="Bypass the cache if the last compute for this key is older than 30 s"),
]
PageQ = Annotated[int, Query(ge=1)]
PageSizeQ = Annotated[Literal[20, 50, 100], Query(alias="pageSize")]
RuleIdPath = Annotated[
    str,
    Path(json_schema_extra={"pattern": r"^[A-Z][A-Z0-9]{1,9}(-[A-Z0-9]{1,10}){1,3}$"}),
]


def health_service(services: Any) -> Any:
    health = getattr(services, "health", None)
    if health is None:
        raise JrError("INTERNAL_ERROR", "Brand health is not configured.")
    return health


@router.get(
    "/brand-health",
    operation_id="getTenantHealth",
    response_model=TenantHealthSnapshot,
    responses={404: ERRORS[404], 422: ERRORS[422], 503: ERRORS[503]},
)
async def get_tenant_health(
    ctx: TenantCtx,
    services: ServicesDep,
    from_: FromQ = None,
    to: ToQ = None,
    brand_id: BrandQ = None,
    channel_id: ChannelQ = None,
    engine_id: EngineQ = None,
    refresh: RefreshQ = False,
) -> TenantHealthSnapshot:
    """Summary metrics, daily series, slop bands, fidelity, refusals, safety, cost, credits,
    latency and value for the tenant and query."""
    health = health_service(services)
    query = await health.parse(ctx, from_, to, brand_id, channel_id, engine_id)
    return await health.tenant_snapshot(ctx, query, force=refresh)


@router.get(
    "/brand-health/options",
    operation_id="getHealthFilterOptions",
    response_model=HealthFilterOptions,
)
async def get_health_options(ctx: TenantCtx, services: ServicesDep) -> HealthFilterOptions:
    """Filter options from the tenant's own brands, channels used, allowed engines, presets."""
    return await health_service(services).options(ctx)


@router.get(
    "/brand-health/engines",
    operation_id="getHealthEngines",
    response_model=EngineBreakdown,
    responses={404: ERRORS[404], 422: ERRORS[422], 503: ERRORS[503]},
)
async def get_health_engines(
    ctx: TenantCtx,
    services: ServicesDep,
    from_: FromQ = None,
    to: ToQ = None,
    brand_id: BrandQ = None,
    channel_id: ChannelQ = None,
) -> EngineBreakdown:
    """Per image engine breakdown for the tenant and query."""
    health = health_service(services)
    query = await health.parse(ctx, from_, to, brand_id, channel_id, None)
    return await health.engines(ctx, query)


@router.get(
    "/brand-health/rules",
    operation_id="listHealthRules",
    response_model=RulePage,
    responses={404: ERRORS[404], 422: ERRORS[422], 503: ERRORS[503]},
)
async def list_health_rules(
    ctx: TenantCtx,
    services: ServicesDep,
    from_: FromQ = None,
    to: ToQ = None,
    brand_id: BrandQ = None,
    channel_id: ChannelQ = None,
    engine_id: EngineQ = None,
    page: PageQ = 1,
    page_size: PageSizeQ = 20,
) -> RulePage:
    """Top violated rules for the tenant and query, ordered by occurrences then severity."""
    health = health_service(services)
    query = await health.parse(ctx, from_, to, brand_id, channel_id, engine_id)
    return await health.rules(ctx, query, page, page_size)


@router.get(
    "/brand-health/rules/{ruleId}/occurrences",
    operation_id="listHealthRuleOccurrences",
    response_model=OccurrencePage,
    responses={404: ERRORS[404], 422: ERRORS[422], 503: ERRORS[503]},
)
async def list_health_rule_occurrences(
    ruleId: RuleIdPath,
    ctx: TenantCtx,
    services: ServicesDep,
    from_: FromQ = None,
    to: ToQ = None,
    brand_id: BrandQ = None,
    channel_id: ChannelQ = None,
    engine_id: EngineQ = None,
    page: PageQ = 1,
    page_size: PageSizeQ = 20,
) -> OccurrencePage:
    """Occurrences of one rule with links to run, composed asset and audit record."""
    health = health_service(services)
    query = await health.parse(ctx, from_, to, brand_id, channel_id, engine_id)
    return await health.occurrences(ctx, ruleId, query, page, page_size)


@router.get(
    "/brand-health/card",
    operation_id="getSellerHealthCard",
    response_model=SellerHealthCard,
)
async def get_seller_health_card(
    ctx: TenantCtx,
    services: ServicesDep,
    period: Annotated[Literal["month", "30d"], Query()] = "month",
) -> SellerHealthCard:
    """Seller home card for this month or the last 30 days."""
    return await health_service(services).seller_card(ctx, period)


@router.get("/brand-health/eval", operation_id="getHealthEval", response_model=EvalTile)
async def get_health_eval(ctx: TenantCtx, services: ServicesDep) -> EvalTile:
    """Latest valid eval summary (016) with targets and history; report link omitted."""
    return await health_service(services).eval_tile(ctx, operator=False)


@router.get(
    "/brand-health/export",
    operation_id="getHealthExportDataset",
    response_model=ExportDataset,
    responses={404: ERRORS[404], 422: ERRORS[422], 503: ERRORS[503]},
)
async def get_health_export(
    ctx: TenantCtx,
    services: ServicesDep,
    format: Annotated[Literal["csv", "xlsx", "pdf"], Query()],
    from_: FromQ = None,
    to: ToQ = None,
    brand_id: BrandQ = None,
    channel_id: ChannelQ = None,
    engine_id: EngineQ = None,
) -> ExportDataset:
    """Sheet data for the current query; writes audit `health.exported`."""
    health = health_service(services)
    query = await health.parse(ctx, from_, to, brand_id, channel_id, engine_id)
    return await health.export_dataset(ctx, query, format)
