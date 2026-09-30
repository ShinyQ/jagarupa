"""Forwarding client for the api internal tool service (research R2, interfaces 011).

POST {INTERNAL_API_URL}/internal/v1/tools/{tool} with an Entra token for API_AUDIENCE (id-jr-mcp)
and the tenant resolved by the MCP server. The tenant never comes from tool arguments.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable, Mapping
from typing import Any

import anyio
import httpx

from app.auth.caller import Caller

logger = logging.getLogger(__name__)

TokenProvider = Callable[[], Awaitable[str]]
TIMEOUT_SECONDS = 10.0


class ToolCallError(Exception):
    """The api call failed; `code` is the tool errorCode it maps to."""

    def __init__(self, code: str, *, status: int = 0, api_code: str = "") -> None:
        super().__init__(code)
        self.code = code
        self.status = status
        self.api_code = api_code


def map_status(status: int) -> str:
    if status == 422:
        return "BAD_ARGS"
    if status == 404:
        return "NOT_FOUND"
    return "INTERNAL"


class EntraTokenProvider:
    """Token of id-jr-mcp for `${API_AUDIENCE}/.default`, cached until 5 minutes before expiry."""

    def __init__(self, audience: str, client_id: str = "", credential: Any = None) -> None:
        if credential is None:
            from azure.identity import DefaultAzureCredential

            credential = DefaultAzureCredential(managed_identity_client_id=client_id or None)
        self._credential = credential
        self._scope = f"{audience.rstrip('/')}/.default"
        self._token = ""
        self._expires_on = 0.0

    async def __call__(self) -> str:
        if not self._token or time.time() > self._expires_on - 300:
            access = await anyio.to_thread.run_sync(self._credential.get_token, self._scope)
            self._token, self._expires_on = access.token, float(access.expires_on)
        return self._token


class ApiClient:
    def __init__(
        self,
        base_url: str,
        token_provider: TokenProvider | None,
        *,
        timeout: float = TIMEOUT_SECONDS,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._token_provider = token_provider
        self._client = httpx.AsyncClient(timeout=timeout, transport=transport)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def call_tool(
        self,
        tool: str,
        arguments: dict[str, Any],
        caller: Caller,
        *,
        request_id: str,
        trace_headers: Mapping[str, str],
    ) -> dict[str, Any]:
        if not self._base_url or self._token_provider is None:
            logger.error("INTERNAL_API_URL or API_AUDIENCE not configured")
            raise ToolCallError("INTERNAL")
        try:
            token = await self._token_provider()
        except Exception as exc:  # noqa: BLE001 - never leak credential errors to the caller
            logger.exception("Entra token for the api could not be acquired")
            raise ToolCallError("INTERNAL") from exc
        headers = {
            "authorization": f"Bearer {token}",
            "content-type": "application/json",
            "x-jr-tool-tenant": caller.tenant_id,
            "x-jr-tool-caller-class": caller.caller_class,
            "x-request-id": request_id,
            **trace_headers,
        }
        if caller.run_id:
            headers["x-jr-run-id"] = caller.run_id
        if caller.caller_class == "workflow" and caller.token:
            headers["x-jr-tenant-context"] = caller.token
        try:
            response = await self._client.post(
                f"{self._base_url}/internal/v1/tools/{tool}", json=arguments, headers=headers
            )
        except httpx.TimeoutException as exc:
            raise ToolCallError("TIMEOUT") from exc
        except httpx.HTTPError as exc:
            logger.warning("api tool call %s failed: %s", tool, type(exc).__name__)
            raise ToolCallError("INTERNAL") from exc
        if response.status_code == 200:
            try:
                body = response.json()
            except ValueError as exc:
                raise ToolCallError("INTERNAL", status=200) from exc
            if not isinstance(body, dict):
                raise ToolCallError("INTERNAL", status=200)
            return body
        raise ToolCallError(
            map_status(response.status_code),
            status=response.status_code,
            api_code=_envelope_code(response),
        )


def _envelope_code(response: httpx.Response) -> str:
    try:
        error = response.json().get("error", {})
    except (ValueError, AttributeError):
        return ""
    code = error.get("code", "") if isinstance(error, dict) else ""
    return code if isinstance(code, str) else ""
