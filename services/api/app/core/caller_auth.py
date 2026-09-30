"""Web caller verification (research R1, FR-017).

The web tier calls the api with an Entra access token of its managed identity. The token is
verified (signature via JWKS, issuer, audience, trusted `oid`) BEFORE any `X-JR-*` header is read.
Only then are the server-built identity headers parsed. Browsers never reach the api (internal
ingress), and the web tier drops inbound `X-JR-*` headers.
"""

from __future__ import annotations

import asyncio
import logging
import re
import uuid
from dataclasses import dataclass
from typing import Annotated, Any, Protocol

import jwt
from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import Settings
from app.core.errors import JrError

logger = logging.getLogger(__name__)

USER_ID_RE = re.compile(r"^u-[a-z0-9-]{1,64}$")
TENANT_ID_RE = re.compile(r"^t-[a-z0-9-]{3,60}$")

bearer = HTTPBearer(
    scheme_name="webCaller",
    description="Entra token of the web managed identity",
    auto_error=False,
)


class CallerVerifier(Protocol):
    def verify(self, token: str) -> dict[str, Any]:
        """Return verified claims or raise JrError(UNAUTHENTICATED)."""


class EntraCallerVerifier:
    """Verifies Entra v1/v2 access tokens issued to the trusted web identity."""

    def __init__(self, settings: Settings) -> None:
        tid = settings.azure_tenant_id
        self._audiences = settings.api_audiences
        # 011: the MCP identity (API_TOOL_CALLER_OIDS) is verified here too; the routes decide:
        # web identity only on public routes, MCP identity only on /internal/v1/tools/*.
        self._trusted = settings.trusted_caller_oids | settings.tool_caller_oids
        self._issuers = [
            f"https://login.microsoftonline.com/{tid}/v2.0",
            f"https://sts.windows.net/{tid}/",
        ]
        self._jwks = jwt.PyJWKClient(
            f"https://login.microsoftonline.com/{tid}/discovery/v2.0/keys", cache_keys=True
        )

    def verify(self, token: str) -> dict[str, Any]:
        try:
            key = self._jwks.get_signing_key_from_jwt(token)
            claims = jwt.decode(
                token,
                key.key,
                algorithms=["RS256"],
                audience=self._audiences,
                issuer=self._issuers,
                options={"require": ["exp", "iss", "aud"]},
            )
        except Exception as exc:  # noqa: BLE001 - any failure means unauthenticated
            logger.info("Caller token rejected: %s", type(exc).__name__)
            raise JrError("UNAUTHENTICATED") from exc
        oid = str(claims.get("oid", "")).lower()
        if not oid or oid not in self._trusted:
            raise JrError("UNAUTHENTICATED", "Caller is not a trusted web identity.")
        return claims


def refuse_tool_caller(request: Request, oid: str) -> None:
    """011 caller guard: the MCP identity may call only `/internal/v1/tools/*`."""
    services = getattr(request.app.state, "services", None)
    settings = getattr(services, "settings", None)
    if settings is None:
        return
    oid = oid.lower()
    if oid in settings.tool_caller_oids and oid not in settings.trusted_caller_oids:
        raise JrError("TOOL_CALLER_FORBIDDEN")


@dataclass(frozen=True)
class CallerIdentity:
    user_id: str
    tenant_id: str | None
    demo: bool
    request_id: str
    caller_oid: str


async def get_caller(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
    x_jr_user_id: Annotated[str | None, Header(alias="X-JR-User-Id")] = None,
    x_jr_tenant_id: Annotated[
        str | None,
        Header(alias="X-JR-Tenant-Id", description="Set by the web tier from the signed session"),
    ] = None,
    x_jr_demo: Annotated[str | None, Header(alias="X-JR-Demo")] = None,
    x_request_id: Annotated[str | None, Header(alias="X-Request-Id")] = None,
) -> CallerIdentity:
    if credentials is None or not credentials.credentials:
        raise JrError("UNAUTHENTICATED")
    verifier: CallerVerifier = request.app.state.caller_verifier
    claims = await asyncio.to_thread(verifier.verify, credentials.credentials)
    refuse_tool_caller(request, str(claims.get("oid", "")))

    user_id = (x_jr_user_id or "").strip()
    if not USER_ID_RE.match(user_id):
        raise JrError("UNAUTHENTICATED", "Missing or invalid X-JR-User-Id.")
    tenant_id = (x_jr_tenant_id or "").strip() or None
    if tenant_id is not None and not TENANT_ID_RE.match(tenant_id):
        raise JrError("UNAUTHENTICATED", "Invalid X-JR-Tenant-Id.")
    demo_raw = (x_jr_demo or "0").strip()
    if demo_raw not in {"0", "1"}:
        raise JrError("UNAUTHENTICATED", "Invalid X-JR-Demo.")
    request_id = (x_request_id or "").strip()[:64] or str(uuid.uuid4())
    request.state.request_id = request_id
    return CallerIdentity(
        user_id=user_id,
        tenant_id=tenant_id,
        demo=demo_raw == "1",
        request_id=request_id,
        caller_oid=str(claims.get("oid", "")),
    )
