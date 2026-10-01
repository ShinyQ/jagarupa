"""Approval operations (feature 010, openapi.approval.yaml). Thin: every operation calls the
approval service or the audit viewer; tenant and person only from the verified caller context."""

from __future__ import annotations

from typing import Annotated, Any, Literal

from fastapi import APIRouter, Path, Query

from app.api.deps import ServicesDep
from app.approval.schemas import ClearanceRequest, DecisionRequest
from app.core.errors import JrError, error_body
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["approval"])

RunIdPath = Annotated[str, Path(pattern=r"^r-[0-9A-Za-z]{10,40}$")]
ApprovalIdPath = Annotated[str, Path(pattern=r"^ap-[0-9A-Za-z]{10,40}$")]
ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (403, 404, 409, 422)
}


def _service(services: Any):
    slice_ = getattr(services, "approval", None)
    if slice_ is None or slice_.service is None:
        raise JrError("NOT_FOUND")
    return slice_.service


@router.get(
    "/runs/{runId}/approval",
    operation_id="getRunApproval",
    responses={404: ERRORS[404]},
    summary="Approval view of a run's result (approval-request.v1).",
)
async def get_run_approval(
    runId: RunIdPath,  # noqa: N803 - path name from the contract
    ctx: TenantCtx,
    services: ServicesDep,
) -> dict[str, Any]:
    return await _service(services).for_run(ctx, runId)


@router.get(
    "/approvals/{approvalId}",
    operation_id="getApproval",
    responses={404: ERRORS[404]},
    summary="Approval view by id (approval-request.v1).",
)
async def get_approval(
    approvalId: ApprovalIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
) -> dict[str, Any]:
    return await _service(services).get(ctx, approvalId)


@router.post(
    "/approvals/{approvalId}/decisions",
    operation_id="decideApproval",
    responses={c: ERRORS[c] for c in (403, 404, 409, 422)},
    summary="Seller decision per the frozen state machine (approve_by_export, seller_revise, "
    "withdraw). approve_by_export (method download, zip or share) is sent by the web export flow "
    "and seals asset audit records before committing. Demo allowed.",
)
async def decide_approval(
    approvalId: ApprovalIdPath,  # noqa: N803
    body: DecisionRequest,
    ctx: TenantCtx,
    services: ServicesDep,
) -> dict[str, Any]:
    return await _service(services).decide(ctx, approvalId, body.model_dump(exclude_none=True))


@router.post(
    "/approvals/{approvalId}/clearances",
    operation_id="clearApprovalItem",
    responses={c: ERRORS[c] for c in (403, 404, 409, 422)},
    summary="Owner confirmation of an open MAJOR finding (008, status final). BLOCKER never. "
    "Demo allowed.",
)
async def clear_approval_item(
    approvalId: ApprovalIdPath,  # noqa: N803
    body: ClearanceRequest,
    ctx: TenantCtx,
    services: ServicesDep,
) -> dict[str, Any]:
    return await _service(services).clear(ctx, approvalId, body.model_dump(exclude_none=True))


@router.get(
    "/approvals/{approvalId}/revision-prefill",
    operation_id="getRevisionPrefill",
    responses={404: ERRORS[404], 409: ERRORS[409]},
    summary="Original brief of the request's run with revisionOf plus the revision feedback.",
)
async def get_revision_prefill(
    approvalId: ApprovalIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
) -> dict[str, Any]:
    return await _service(services).revision_prefill(ctx, approvalId)


@router.get(
    "/approvals/{approvalId}/audit-export",
    operation_id="exportApprovalAudit",
    responses={c: ERRORS[c] for c in (403, 404, 409)},
    summary="Authoritative JSON audit export (audit-export.v1) with chain verification; writes "
    "audit.exported.",
)
async def export_approval_audit(
    approvalId: ApprovalIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
    format: Literal["json", "pdf"] = Query(default="json"),  # noqa: A002 - contract name
    locale: Literal["id", "en"] = Query(default="id"),
) -> dict[str, Any]:
    return await services.approval.viewer.export(ctx, approvalId, format, locale)
