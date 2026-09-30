"""Caller class resolution and the per-class tool allow-list (research R5)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from app.auth.keys import KeyRing
from app.auth.tenant_keys import TenantKeyMap
from app.auth.token import TokenError, TokenVerifier

CallerClass = Literal["workflow", "connection"]
TOKEN_HEADER = "x-jr-tenant-context"


class AuthError(Exception):
    """Unauthenticated; `reason` is a low-cardinality label for telemetry (never the key)."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class Caller:
    tenant_id: str
    caller_class: CallerClass
    run_id: str = ""
    # The original tenant context token, forwarded unchanged to the api for workflow calls.
    token: str = ""


class CallerResolver:
    def __init__(
        self,
        workflow_keys: KeyRing,
        tenant_keys: TenantKeyMap,
        verifier: TokenVerifier | None,
    ) -> None:
        self._workflow_keys = workflow_keys
        self._tenant_keys = tenant_keys
        self._verifier = verifier

    async def resolve(self, api_key: str | None, token: str | None) -> Caller:
        if not api_key:
            raise AuthError("missing_key")
        is_workflow = self._workflow_keys.matches(api_key)
        tenant_id = self._tenant_keys.lookup(api_key)
        if is_workflow and tenant_id:
            raise AuthError("ambiguous_key")
        if is_workflow:
            if not token:
                raise AuthError("missing_token")
            if self._verifier is None:
                raise AuthError("token_unverifiable")
            try:
                context = await self._verifier.verify(token)
            except TokenError as exc:
                raise AuthError("invalid_token") from exc
            return Caller(
                tenant_id=context.tenant_id,
                caller_class="workflow",
                run_id=context.run_id,
                token=token,
            )
        if tenant_id:
            if token is not None:
                # A tenant key never carries a token: both at once is an ambiguous caller.
                raise AuthError("ambiguous_caller")
            return Caller(tenant_id=tenant_id, caller_class="connection")
        raise AuthError("wrong_key")


def tool_allowed(caller: Caller, tool: str, allowed: dict[str, frozenset[str]]) -> bool:
    return tool in allowed.get(caller.caller_class, frozenset())
