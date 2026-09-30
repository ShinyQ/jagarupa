"""Guardian report and evidence links (feature 007, contracts/openapi.guardian.yaml). Thin: tenant
only from the verified caller context; reads only (allowed for demo sessions)."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Path, Query

from app.api.deps import ServicesDep
from app.api.v1.schemas import ReadLink
from app.core.errors import JrError, error_body
from app.guardian.report import GuardianReports
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["guardian"])

RunIdPath = Annotated[str, Path(pattern=r"^r-[0-9A-Za-z]{10,40}$")]
ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (404, 409)
}


def _reports(services: Any) -> GuardianReports:
    repo = getattr(services, "guardian_repo", None)
    if repo is None:
        raise JrError("GUARDIAN_REPORT_UNAVAILABLE", details={"state": "unconfigured"})
    return GuardianReports(repo, services.run_repo, getattr(services, "guardian_evidence", None))


@router.get(
    "/runs/{runId}/guardian",
    operation_id="getGuardianReport",
    responses={404: ERRORS[404], 409: ERRORS[409]},
)
async def get_guardian_report(
    runId: RunIdPath, ctx: TenantCtx, services: ServicesDep
) -> dict[str, Any]:
    """All Guardian verdicts of a campaign run (guardian-report.v1)."""
    return await _reports(services).report(ctx, runId)


@router.get(
    "/runs/{runId}/guardian/evidence-link",
    operation_id="getGuardianEvidenceLink",
    response_model=ReadLink,
    responses={404: ERRORS[404]},
)
async def get_guardian_evidence_link(
    runId: RunIdPath,
    ctx: TenantCtx,
    services: ServicesDep,
    verdictId: Annotated[str, Query(pattern=r"^gv-[0-9A-Za-z_-]{10,160}$")],
    ref: Annotated[str, Query(max_length=512)],
) -> dict[str, str]:
    """Per-blob 15-minute read link for one evidence file of one verdict."""
    return await _reports(services).evidence_link(ctx, runId, verdictId, ref)
