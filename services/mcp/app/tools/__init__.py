"""Tool registry and dispatch for the four campaign tools (research R5, R6).

tools/list publishes the frozen contracts unchanged. tools/call enforces, in order: resolved
caller, per-class allow-list, frozen input schema (undeclared arguments are BAD_ARGS), semantic
checks, the api call under a timeout, output sanitizing and frozen output schema validation.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any

import anyio
from jsonschema import Draft202012Validator
from mcp import types
from mcp.server.context import ServerRequestContext
from mcp.shared.exceptions import MCPError
from starlette.requests import Request

from app.api_client import ApiClient, ToolCallError
from app.auth.caller import Caller, tool_allowed
from app.config import ToolPolicy
from app.contracts import ToolContract
from app.sanitize import sanitize_output
from app.telemetry import outbound_trace_headers, record_refusal, tool_span
from app.tools.base import ToolHandler
from app.tools.find_similar_assets import FindSimilarAssets
from app.tools.list_campaigns import ListCampaigns
from app.tools.save_asset import SaveAsset
from app.tools.validate_channel_spec import ValidateChannelSpec

logger = logging.getLogger(__name__)

CALLER_STATE_KEY = "jr_caller"
REQUEST_ID_STATE_KEY = "jr_request_id"
HANDLERS: tuple[type[ToolHandler], ...] = (
    FindSimilarAssets,
    ListCampaigns,
    SaveAsset,
    ValidateChannelSpec,
)
_REQUEST_ID_RE = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


def _mcp_tool(contract: ToolContract) -> types.Tool:
    annotations = (
        types.ToolAnnotations.model_validate(contract.annotations)
        if contract.annotations is not None
        else None
    )
    return types.Tool(
        name=contract.name,
        description=contract.description,
        input_schema=contract.input_schema,
        output_schema=contract.output_schema,
        annotations=annotations,
    )


def _with_defaults(arguments: dict[str, Any], schema: dict[str, Any]) -> dict[str, Any]:
    filled = dict(arguments)
    for name, prop in schema.get("properties", {}).items():
        if name not in filled and "default" in prop:
            filled[name] = prop["default"]
    return filled


def _text(payload: dict[str, Any]) -> list[types.ContentBlock]:
    return [types.TextContent(type="text", text=json.dumps(payload, ensure_ascii=False))]


def request_caller(request: Request | None) -> tuple[Caller | None, str, dict[str, str]]:
    if request is None:
        return None, "", {}
    state = request.scope.get("state", {})
    return (
        state.get(CALLER_STATE_KEY),
        state.get(REQUEST_ID_STATE_KEY, ""),
        {key: value for key, value in request.headers.items()},
    )


def request_id_from(headers: dict[str, str], fallback: str) -> str:
    inbound = headers.get("x-request-id", "")
    return inbound if _REQUEST_ID_RE.fullmatch(inbound) else fallback


class ToolService:
    def __init__(
        self,
        contracts: dict[str, ToolContract],
        policy: ToolPolicy,
        api_client: ApiClient,
    ) -> None:
        self._contracts = contracts
        self._policy = policy
        self._api = api_client
        self._handlers = {cls.name: cls(contracts[cls.name]) for cls in HANDLERS}
        self._input_validators = {
            name: Draft202012Validator(contract.input_schema)
            for name, contract in contracts.items()
        }
        self._output_validators = {
            name: Draft202012Validator(contract.output_schema)
            for name, contract in contracts.items()
        }
        self._tools = {name: _mcp_tool(contract) for name, contract in contracts.items()}

    async def list_tools(
        self, ctx: ServerRequestContext[Any, Any], params: types.PaginatedRequestParams | None
    ) -> types.ListToolsResult:
        caller, _, _ = request_caller(ctx.request)
        names = sorted(self._tools)
        if caller is not None:
            names = [name for name in names if tool_allowed(caller, name, self._policy.allowed)]
        return types.ListToolsResult(tools=[self._tools[name] for name in names])

    async def call_tool(
        self, ctx: ServerRequestContext[Any, Any], params: types.CallToolRequestParams
    ) -> types.CallToolResult:
        caller, request_id, headers = request_caller(ctx.request)
        if caller is None:
            raise MCPError(code=types.INVALID_REQUEST, message="Unauthenticated")
        handler = self._handlers.get(params.name)
        if handler is None:
            raise MCPError(code=types.INVALID_PARAMS, message=f"Unknown tool: {params.name}")
        arguments = params.arguments or {}
        with tool_span(
            handler.name,
            tenant_id=caller.tenant_id,
            run_id=caller.run_id,
            caller_class=caller.caller_class,
            headers=headers,
        ) as span:
            result, code, output = await self._call(handler, caller, arguments, request_id, headers)
            span.error_code = code
            span.result_count = handler.result_count(output) if not code else 0
            return result

    async def _call(
        self,
        handler: ToolHandler,
        caller: Caller,
        arguments: dict[str, Any],
        request_id: str,
        headers: dict[str, str],
    ) -> tuple[types.CallToolResult, str, dict[str, Any]]:
        if not tool_allowed(caller, handler.name, self._policy.allowed):
            record_refusal("caller_not_allowed")
            return self._failure(handler, "CALLER_NOT_ALLOWED", arguments)
        if not self._input_validators[handler.name].is_valid(arguments):
            return self._failure(handler, "BAD_ARGS", arguments)
        arguments = _with_defaults(arguments, handler.contract.input_schema)
        if not handler.check(arguments):
            return self._failure(handler, "BAD_ARGS", arguments)
        try:
            with anyio.fail_after(self._policy.timeout_seconds):
                output = await self._api.call_tool(
                    handler.name,
                    arguments,
                    caller,
                    request_id=request_id_from(headers, request_id),
                    trace_headers=outbound_trace_headers(headers),
                )
        except TimeoutError:
            return self._failure(handler, "TIMEOUT", arguments)
        except ToolCallError as exc:
            return self._failure(handler, handler.resolve_code(exc.code, exc.api_code), arguments)
        if not handler.passthrough:
            output = sanitize_output(output, handler.contract.output_schema)
        if not self._output_validators[handler.name].is_valid(output):
            logger.error("api output for %s violates the frozen output schema", handler.name)
            return self._failure(handler, "INTERNAL", arguments)
        code = "" if handler.passthrough else str(output.get("errorCode", ""))
        return (
            types.CallToolResult(content=_text(output), structured_content=output),
            code,
            output,
        )

    def _failure(
        self, handler: ToolHandler, code: str, arguments: dict[str, Any]
    ) -> tuple[types.CallToolResult, str, dict[str, Any]]:
        code = handler.resolve_code(code)
        output = handler.error_output(code, arguments)
        if handler.passthrough:
            return types.CallToolResult(content=_text(output), is_error=True), code, output
        return (
            types.CallToolResult(content=_text(output), structured_content=output),
            code,
            output,
        )
