"""POST /api/v1/identity/resolve: server-only, called by the web after every sign-in (R4)."""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import ServicesDep
from app.api.v1.schemas import IdentityResolveRequest, IdentityResolveResponse
from app.core.caller_auth import CallerIdentity, get_caller
from app.tenancy.service import IdentityClaims

router = APIRouter(tags=["identity"])


@router.post(
    "/identity/resolve",
    operation_id="resolveIdentity",
    response_model=IdentityResolveResponse,
    summary="Upsert the signed-in person, provision an allowlisted seller tenant on first Entra "
    "ID sign-in, resolve the person's one tenant.",
)
async def resolve_identity(
    body: IdentityResolveRequest,
    services: ServicesDep,
    _caller: Annotated[CallerIdentity, Depends(get_caller)],
) -> IdentityResolveResponse:
    resolved = await services.tenancy.resolve(
        IdentityClaims(
            provider=body.provider,
            issuer=body.issuer,
            subject=body.subject,
            email=body.email,
            email_verified=body.emailVerified,
            display_name=body.displayName,
        )
    )
    return IdentityResolveResponse(
        userId=resolved.user_id,
        activeTenantId=resolved.active_tenant_id,
        provisioned=resolved.provisioned,
    )
