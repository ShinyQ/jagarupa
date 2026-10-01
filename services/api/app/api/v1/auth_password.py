"""POST /api/v1/auth/password: seeded email + password sign-in (constitution v2.1.0, FR-005a).

Server-only like `/identity/resolve`: the web calls it from its sign-in route with its caller token
and the derived user id (`X-JR-User-Id`, no tenant, not demo) before any session exists.
"""

from typing import Annotated

from fastapi import APIRouter, Depends

from app.api.deps import ServicesDep
from app.api.v1.schemas import PasswordLoginRequest, PasswordLoginResponse
from app.core.caller_auth import CallerIdentity, get_caller
from app.core.errors import JrError
from app.tenancy.password import password_user_id

router = APIRouter(tags=["identity"])


@router.post(
    "/auth/password",
    operation_id="passwordLogin",
    response_model=PasswordLoginResponse,
    summary="Verify a seeded email + password account and resolve its one tenant. Generic 401 "
    "INVALID_CREDENTIALS on any mismatch, 429 RATE_LIMITED after 5 attempts per email or client "
    "address in 15 minutes, 403 PASSWORD_LOGIN_DISABLED when the flag is off.",
)
async def password_login(
    body: PasswordLoginRequest,
    services: ServicesDep,
    caller: Annotated[CallerIdentity, Depends(get_caller)],
) -> PasswordLoginResponse:
    if not services.password_auth.enabled:
        raise JrError("PASSWORD_LOGIN_DISABLED")
    # The web derives the same id from the typed email; anything else is not a sign-in call.
    if caller.demo or caller.tenant_id is not None:
        raise JrError("UNAUTHENTICATED")
    if caller.user_id != password_user_id(body.email):
        raise JrError("INVALID_CREDENTIALS")
    result = await services.password_auth.login(
        body.email, body.password, body.clientIp, caller.request_id
    )
    return PasswordLoginResponse(
        userId=result.user_id,
        activeTenantId=result.active_tenant_id,
        email=result.email,
        displayName=result.display_name,
    )
