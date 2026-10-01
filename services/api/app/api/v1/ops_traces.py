"""Operator trace view endpoint (feature 016 T055, FR-046).

Behind `require_platform_ops` (registered in the v1 router); the run is resolved across tenants
server-side and the response carries only registry attributes with sensitivity id, enum or
metric. No operation accepts a tenant id.
"""

from __future__ import annotations

from typing import Annotated, Literal

from fastapi import APIRouter, Path
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import ServicesDep
from app.core.errors import error_body
from app.eval.ops_guard import OpsCtx
from app.eval.traces import get_traces

router = APIRouter(prefix="/ops/traces", tags=["ops-traces"])

# Run ids are `r-<ulid>` (001); the `run_` spelling of the 016 fragment is accepted too.
RunIdPath = Annotated[str, Path(pattern=r"^(r-[0-9A-Za-z]{10,40}|run_[0-9A-Za-z]{6,40})$")]
ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (403, 404, 410)
}


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TraceSpan(_Body):
    spanId: str
    parentId: str | None
    name: str
    role: Literal["jr-web", "jr-api", "jr-mcp", "foundry", "other"]
    start: str
    durationMs: int
    success: bool
    attributes: dict[str, str | int | float | bool | list[str]]


class RunTrace(_Body):
    runId: str
    traceId: str = Field(pattern=r"^[0-9a-f]{32}$")
    truncated: bool
    portalUrl: str | None
    spans: list[TraceSpan] = Field(max_length=500)


@router.get(
    "/{runId}",
    operation_id="getRunTrace",
    response_model=RunTrace,
    summary="Spans of one run in time order (Log Analytics by operation id), operators only.",
    responses=ERRORS,
)
async def get_run_trace(
    runId: RunIdPath,  # noqa: N803
    ops: OpsCtx,
    services: ServicesDep,
) -> RunTrace:
    view = await get_traces(services).get(runId, ops.user_id, ops.request_id)
    return RunTrace.model_validate(view)
