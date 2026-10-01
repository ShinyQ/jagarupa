"""Platform operator guard for `/api/v1/ops/*` (feature 016, 013 allowlist stand-in).

The web sends `X-JR-Platform-Ops: 1` only for sessions carrying the signed `platformOps` flag
(set at Entra sign-in, never for demo). The api re-checks the verified caller: not demo and the
user id (or its Entra object id) in `PLATFORM_OPS_ALLOWLIST`. Any refusal is `EVAL_FORBIDDEN` plus
an `eval.access_refused` audit entry in `_platform`. Operator routes accept no tenant id.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, Request

from app.core.caller_auth import CallerIdentity, get_caller
from app.core.errors import JrError
from app.eval.context import platform_context


@dataclass(frozen=True)
class OpsContext:
    user_id: str
    request_id: str


async def require_platform_ops(
    request: Request,
    caller: Annotated[CallerIdentity, Depends(get_caller)],
    x_jr_platform_ops: Annotated[str | None, Header(alias="X-JR-Platform-Ops")] = None,
) -> OpsContext:
    services = request.app.state.services
    allow = {v.lower() for v in services.settings.platform_ops_allowlist}
    ok = (
        not caller.demo
        and (x_jr_platform_ops or "").strip() == "1"
        and bool(allow)
        and (caller.user_id.lower() in allow or caller.caller_oid.lower() in allow)
    )
    if not ok:
        reason = "demo" if caller.demo else ("flag" if x_jr_platform_ops != "1" else "allowlist")
        await services.audit.record(
            platform_context(caller.user_id, caller.request_id),
            "eval.access_refused",
            target=f"{request.method} {request.url.path}"[:200],
            after={"reason": reason},
        )
        raise JrError("EVAL_FORBIDDEN")
    return OpsContext(user_id=caller.user_id, request_id=caller.request_id)


OpsCtx = Annotated[OpsContext, Depends(require_platform_ops)]
