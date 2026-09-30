"""GET /api/v1/credits: balance and recent ledger entries of the active tenant."""

from fastapi import APIRouter

from app.api.deps import ServicesDep
from app.api.v1.schemas import CreditSummary
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["credits"])


@router.get("/credits", operation_id="getCredits", response_model=CreditSummary)
async def get_credits(ctx: TenantCtx, services: ServicesDep) -> CreditSummary:
    return CreditSummary.model_validate(await services.ledger.summary(ctx))
