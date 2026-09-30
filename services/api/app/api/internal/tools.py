"""Internal tool routes for the MCP server (feature 011, T016, internal-tools.openapi.yaml).

Thin: validate the body against the frozen tool input schema, resolve the `ToolCall` (MCP identity
only, tenant from the verified channel), call the campaign library services and return the frozen
output schema. Tool-level outcomes (`NOT_FOUND`, `ASSET_NOT_FOUND`, `NOT_ELIGIBLE`, ...) are 200
with `errorCode`; channel and caller failures use the 001 error envelope. Not part of the public
OpenAPI snapshot (kept as `contracts/openapi/internal-tools.snapshot.json`).
"""

from __future__ import annotations

import copy
import logging
from functools import lru_cache
from typing import Any

from fastapi import APIRouter, Body
from jsonschema import Draft202012Validator
from opentelemetry import trace

from app.api.deps import ServicesDep
from app.campaign_library import channel_check
from app.campaign_library.config import tool_contract
from app.campaign_library.final_assets import SaveRefused, refused_output
from app.campaign_library.screening import screen_output
from app.campaign_library.service import ToolError
from app.core.errors import JrError
from app.mcp_client.client import mcp_attrs
from app.tenancy.tool_context import ToolCall, ToolCallDep

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/internal/v1/tools", include_in_schema=False)
_tracer = trace.get_tracer("jagarupa.api.tools")


@lru_cache
def _validators(name: str) -> tuple[Draft202012Validator, Draft202012Validator, dict[str, Any]]:
    contract = tool_contract(name)
    defaults = {
        key: copy.deepcopy(prop["default"])
        for key, prop in contract["inputSchema"].get("properties", {}).items()
        if "default" in prop
    }
    return (
        Draft202012Validator(contract["inputSchema"]),
        Draft202012Validator(contract["outputSchema"]),
        defaults,
    )


def _arguments(name: str, body: Any) -> dict[str, Any]:
    validator, _, defaults = _validators(name)
    if not isinstance(body, dict):
        raise JrError("VALIDATION_ERROR", details={"fields": {"body": "object required"}})
    args = {**defaults, **body}
    errors = sorted(validator.iter_errors(args), key=lambda e: list(e.path))
    if errors:
        field = ".".join(str(p) for p in errors[0].path) or "body"
        raise JrError("VALIDATION_ERROR", details={"fields": {field[:40]: "invalid"}})
    return args


def _checked(name: str, output: dict[str, Any], internal: dict[str, Any]) -> dict[str, Any]:
    _, validator, _ = _validators(name)
    if next(validator.iter_errors(output), None) is not None:
        logger.error("tool %s produced an output outside its schema", name)
        return internal
    return output


async def _brand_of_run(services: Any, call: ToolCall) -> str | None:
    library = getattr(services, "campaign_library", None)
    if library is None or not call.run_id:
        return None
    run = await library.repo.get_run_doc(call.ctx, call.run_id, "run")
    snapshot_id = ((run or {}).get("campaign") or {}).get("brandSnapshotId")
    if not snapshot_id:
        return None
    snapshot = await library.repo.get_run_doc(call.ctx, snapshot_id, "campaign_brand_snapshot")
    return str((snapshot or {}).get("brandId") or "") or None


def _span(tool: str, call: ToolCall) -> Any:
    return _tracer.start_as_current_span(
        f"mcp.internal {tool}",
        attributes=mcp_attrs(
            tenant=call.ctx.tenant_id,
            run=call.run_id,
            mcp__tool=tool,
            mcp__caller_class=call.caller_class,
        ),
    )


def _library(services: Any) -> Any:
    library = getattr(services, "campaign_library", None)
    if library is None:
        raise JrError("SEARCH_UNAVAILABLE", "The campaign library is not configured.")
    return library


@router.post("/find_similar_assets")
async def tool_find_similar_assets(
    call: ToolCallDep, services: ServicesDep, body: Any = Body(default=None)
) -> dict[str, Any]:
    args = _arguments("find_similar_assets", body)
    library = _library(services)
    with _span("find_similar_assets", call) as current:
        brand_id = await _brand_of_run(services, call) if call.caller_class == "workflow" else None
        try:
            output = await library.find_similar(call.ctx, args, brand_id=brand_id)
        except ToolError as exc:
            output = {"results": [], "droppedForSafety": 0, "errorCode": exc.code}
        if call.caller_class == "connection" and output["results"]:
            output = await screen_output(
                "find_similar_assets", output, services.prompt_shield, services.audit, call.ctx
            )
        current.set_attributes(
            mcp_attrs(mcp__error_code=output["errorCode"], mcp__result_count=len(output["results"]))
        )
    return _checked(
        "find_similar_assets",
        output,
        {"results": [], "droppedForSafety": 0, "errorCode": "INTERNAL"},
    )


@router.post("/list_campaigns")
async def tool_list_campaigns(
    call: ToolCallDep, services: ServicesDep, body: Any = Body(default=None)
) -> dict[str, Any]:
    args = _arguments("list_campaigns", body)
    library = _library(services)
    with _span("list_campaigns", call) as current:
        try:
            output = await library.list_campaigns_tool(call.ctx, args)
        except ToolError as exc:
            output = {
                "campaigns": [],
                "nextCursor": "",
                "droppedForSafety": 0,
                "errorCode": exc.code,
            }
        if call.caller_class == "connection" and output["campaigns"]:
            output = await screen_output(
                "list_campaigns", output, services.prompt_shield, services.audit, call.ctx
            )
        current.set_attributes(
            mcp_attrs(
                mcp__error_code=output["errorCode"], mcp__result_count=len(output["campaigns"])
            )
        )
    return _checked(
        "list_campaigns",
        output,
        {"campaigns": [], "nextCursor": "", "droppedForSafety": 0, "errorCode": "INTERNAL"},
    )


@router.post("/save_asset")
async def tool_save_asset(
    call: ToolCallDep, services: ServicesDep, body: Any = Body(default=None)
) -> dict[str, Any]:
    if call.caller_class != "workflow":
        raise JrError("TOOL_CALLER_FORBIDDEN")
    args = _arguments("save_asset", body)
    final_assets = getattr(services, "final_assets", None)
    if final_assets is None:
        return refused_output("INTERNAL", args["composedAssetId"])
    with _span("save_asset", call) as current:
        try:
            outcome = await final_assets.save(
                call.ctx,
                args["composedAssetId"],
                args["idempotencyKey"],
                run_id=call.run_id,
                saved_via="mcp",
                actor="mcp:workflow",
            )
            output = outcome.tool_output()
        except SaveRefused as exc:
            output = refused_output(exc.code, args["composedAssetId"])
        current.set_attributes(mcp_attrs(mcp__error_code=output["errorCode"]))
    return _checked("save_asset", output, refused_output("INTERNAL", args["composedAssetId"]))


@router.post("/validate_channel_spec")
async def tool_validate_channel_spec(
    call: ToolCallDep, services: ServicesDep, body: Any = Body(default=None)
) -> dict[str, Any]:
    del services
    args = _arguments("validate_channel_spec", body)
    check = channel_check.get()
    if check is None:
        raise JrError("CHANNEL_CHECK_UNAVAILABLE")
    with _span("validate_channel_spec", call):
        output = await check.validate(call.ctx, args)
    _, validator, _ = _validators("validate_channel_spec")
    if next(validator.iter_errors(output), None) is not None:
        raise JrError("INTERNAL_ERROR")
    return output
