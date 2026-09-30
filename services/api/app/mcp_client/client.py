"""Plain MCP client of the api (feature 011, FR-022, FR-025, FR-030).

The api's Agent Framework pins the `mcp` package below version 2, so this client does not import
it: it speaks JSON-RPC 2.0 over the stateless streamable HTTP endpoint with `httpx`. Every call
carries the workflow key (`x-api-key`) and a fresh tenant context token for the call's tenant and
run, and propagates W3C trace context. The first use after start compares the published tool list
with the frozen hash (`config/mcp/tools.sha256`); on drift the client refuses to use the server.
"""

from __future__ import annotations

import asyncio
import itertools
import json
import logging
import time
from collections.abc import Iterator
from contextlib import contextmanager
from typing import TYPE_CHECKING, Any

import httpx
from opentelemetry import metrics, propagate, trace

from app.mcp_client.hash_check import matches_contract

if TYPE_CHECKING:
    from app.mcp_client.token_issuer import TenantTokenIssuer
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

_tracer = trace.get_tracer("jagarupa.mcp.client")
_meter = metrics.get_meter("jagarupa.mcp.client")
_calls = _meter.create_counter("jr.mcp.client.calls")
_fallbacks = _meter.create_counter("jr.mcp.client.fallbacks")
_latency = _meter.create_histogram("jr.mcp.client.latency", unit="ms")

MCP_ATTRS = frozenset(
    {
        "tenant",
        "run",
        "mcp.tool",
        "mcp.caller_class",
        "mcp.error_code",
        "mcp.result_count",
        "mcp.fallback",
    }
)


class McpUnavailable(Exception):
    """The server could not answer (connect error, 5xx, timeout, 429, hash drift or protocol
    error); the caller falls back to in-process services (FR-023)."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def mcp_attrs(**attrs: Any) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for key, value in attrs.items():
        name = key.replace("__", ".")
        if name not in MCP_ATTRS:
            raise ValueError(f"span attribute {name!r} is not allowed")
        if value is None:
            continue
        out[f"jagarupa.{name}"] = value if isinstance(value, bool | int | float) else str(value)
    return out


@contextmanager
def tool_span(kind: str, tool: str, ctx: TenantContext, run_id: str | None) -> Iterator[Any]:
    started = time.monotonic()
    with _tracer.start_as_current_span(
        f"mcp.{kind} {tool}",
        kind=trace.SpanKind.CLIENT if kind == "client" else trace.SpanKind.INTERNAL,
        attributes=mcp_attrs(
            tenant=ctx.tenant_id, run=run_id, mcp__tool=tool, mcp__caller_class="workflow"
        ),
    ) as current:
        try:
            yield current
        finally:
            elapsed = (time.monotonic() - started) * 1000
            _latency.record(elapsed, {"tool": tool, "kind": kind})


def record_fallback(current: Any, tool: str, reason: str) -> None:
    current.set_attributes(mcp_attrs(mcp__fallback=True, mcp__error_code=reason[:40]))
    _fallbacks.add(1, {"tool": tool, "reason": reason[:40]})
    # Alert A18 counts these log records (more than 5 in 15 minutes).
    logger.warning("jagarupa.mcp.fallback tool=%s reason=%s", tool, reason[:40])


def _parse_body(response: httpx.Response) -> dict[str, Any]:
    ctype = response.headers.get("content-type", "")
    if "text/event-stream" in ctype:
        for block in response.text.split("\n\n"):
            data = [line[5:].strip() for line in block.splitlines() if line.startswith("data:")]
            if data:
                return json.loads("\n".join(data))
        raise McpUnavailable("empty_stream")
    return response.json()


class McpClient:
    def __init__(
        self,
        url: str,
        api_key: str,
        issuer: TenantTokenIssuer,
        *,
        timeout: float = 10.0,
        protocol_version: str = "2025-11-25",
        transport: httpx.AsyncBaseTransport | None = None,
        expected_hash: str | None = None,
    ) -> None:
        self.url = url
        self.api_key = api_key
        self.issuer = issuer
        self.timeout = timeout
        self.protocol_version = protocol_version
        self._transport = transport
        self._client: httpx.AsyncClient | None = None
        self._ids = itertools.count(1)
        self._negotiated: str | None = None
        self._checked = False
        self.drifted = False
        self._expected = expected_hash
        self._lock = asyncio.Lock()

    def _http(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(timeout=self.timeout, transport=self._transport)
        return self._client

    async def _headers(self, ctx: TenantContext, run_id: str | None) -> dict[str, str]:
        headers = {
            "x-api-key": self.api_key,
            "X-JR-Tenant-Context": await self.issuer.token(ctx, run_id),
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        }
        if self._negotiated:
            headers["MCP-Protocol-Version"] = self._negotiated
        propagate.inject(headers)
        return headers

    async def _rpc(
        self,
        ctx: TenantContext,
        run_id: str | None,
        method: str,
        params: dict[str, Any] | None,
        *,
        notify: bool = False,
    ) -> dict[str, Any]:
        body: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            body["params"] = params
        if not notify:
            body["id"] = next(self._ids)
        try:
            headers = await self._headers(ctx, run_id)
        except Exception as exc:  # noqa: BLE001 - signing failures fall back in process
            logger.warning("tenant context token unavailable: %s", type(exc).__name__)
            raise McpUnavailable("token_error") from exc
        for attempt in range(2):
            try:
                response = await self._http().post(self.url, json=body, headers=headers)
                break
            except httpx.ConnectError as exc:
                if attempt == 0:
                    continue
                raise McpUnavailable("connect_error") from exc
            except httpx.TimeoutException as exc:
                raise McpUnavailable("timeout") from exc
            except httpx.HTTPError as exc:
                raise McpUnavailable("transport_error") from exc
        if response.status_code == 429:
            raise McpUnavailable("rate_limited")
        if response.status_code >= 500:
            raise McpUnavailable("server_error")
        if response.status_code in (401, 403, 413, 421):
            raise McpUnavailable(f"http_{response.status_code}")
        if notify:
            return {}
        if response.status_code >= 400:
            raise McpUnavailable(f"http_{response.status_code}")
        try:
            payload = _parse_body(response)
        except (ValueError, McpUnavailable) as exc:
            raise McpUnavailable("protocol_error") from exc
        if "error" in payload:
            raise McpUnavailable("rpc_error")
        return payload.get("result") or {}

    async def _ensure_ready(self, ctx: TenantContext, run_id: str | None) -> None:
        if self.drifted:
            raise McpUnavailable("hash_drift")
        if self._checked:
            return
        async with self._lock:
            if self._checked:
                return
            result = await self._rpc(
                ctx,
                run_id,
                "initialize",
                {
                    "protocolVersion": self.protocol_version,
                    "capabilities": {},
                    "clientInfo": {"name": "jr-api", "version": "0.11.0"},
                },
            )
            self._negotiated = str(result.get("protocolVersion") or self.protocol_version)
            await self._rpc(ctx, run_id, "notifications/initialized", None, notify=True)
            listed = await self._rpc(ctx, run_id, "tools/list", {})
            if not matches_contract(list(listed.get("tools") or []), self._expected):
                self.drifted = True
                # Alert A17 (tool list drift) fires on this record.
                logger.error("jagarupa.mcp.hash_drift published tool list differs from contract")
                raise McpUnavailable("hash_drift")
            self._checked = True

    async def call_tool(
        self,
        ctx: TenantContext,
        name: str,
        arguments: dict[str, Any],
        *,
        run_id: str | None = None,
    ) -> dict[str, Any]:
        """Structured tool output; `McpUnavailable` when the caller must fall back."""
        _calls.add(1, {"tool": name})
        await self._ensure_ready(ctx, run_id)
        result = await self._rpc(ctx, run_id, "tools/call", {"name": name, "arguments": arguments})
        structured = result.get("structuredContent")
        if not isinstance(structured, dict):
            text = next(
                (c.get("text") for c in result.get("content") or [] if c.get("type") == "text"),
                None,
            )
            try:
                structured = json.loads(text) if text else None
            except ValueError:
                structured = None
        if not isinstance(structured, dict):
            raise McpUnavailable("bad_result")
        if result.get("isError") and "errorCode" in structured and len(structured) == 1:
            structured = {"errorCode": structured["errorCode"], "_isError": True}
        if structured.get("errorCode") in ("TIMEOUT", "RATE_LIMITED", "INTERNAL"):
            raise McpUnavailable(str(structured["errorCode"]).lower())
        return structured

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
