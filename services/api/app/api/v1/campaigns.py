"""Campaign engine endpoints (feature 006, contracts/openapi.campaign.yaml). Thin: every operation
calls `CampaignService`; tenant only from the verified caller context. Campaign and replay runs
start through the 001 `createRun` operation (kinds `campaign`, `campaign_replay`); progress streams
through the 001 run events route."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Path, Response
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import ServicesDep
from app.api.v1.schemas import (
    CampaignBriefDraft,
    CampaignEstimate,
    CampaignOptions,
    CampaignRunDetail,
    ChipsRequest,
    PickRequest,
    PinRequest,
    ReadLink,
    Replay,
    ReplayList,
)
from app.campaign.models import PrecheckFinding
from app.campaign.service import CampaignService
from app.core.errors import JrError, error_body
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["campaigns"])

RunIdPath = Annotated[str, Path(pattern=r"^r-[0-9A-Za-z]{10,40}$")]
CandidateIdPath = Annotated[str, Path(pattern=r"^cand-[0-9A-Za-z]{10,40}$")]
ReplayIdPath = Annotated[str, Path(pattern=r"^rp-[0-9A-Za-z]{10,40}$")]
ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (403, 404, 409, 422, 503)
}


class PackVersionRef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    packId: str
    version: int = Field(ge=1)


class PrecheckResultV8(BaseModel):
    """006 `PrecheckResult` extended additively by 008 (openapi.rules.yaml): findings follow
    rule-finding.v1 and the result cites the pack versions and fingerprint it ran with."""

    model_config = ConfigDict(extra="forbid")

    findings: list[PrecheckFinding] = Field(max_length=60)
    canStart: bool = Field(description="False when a BLOCKER finding refuses the start")
    confirmRequired: list[str] = Field(description="Rule ids of open MAJOR findings")
    confirmRequiredFingerprints: list[str] = Field(
        default_factory=list, description="Fingerprints of open MAJOR findings to confirm"
    )
    packVersions: list[PackVersionRef] = Field(max_length=40)
    rulesFingerprint: str = Field(pattern=r"^[a-f0-9]{16,64}$")
    adviceLabel: bool


def _campaign(services: Any) -> CampaignService:
    if getattr(services, "campaign", None) is None:
        raise JrError("INTERNAL_ERROR", "The campaign engine is not configured.")
    return services.campaign


@router.get(
    "/campaigns/options",
    operation_id="getCampaignOptions",
    response_model=CampaignOptions,
    responses={409: ERRORS[409]},
)
async def get_options(ctx: TenantCtx, services: ServicesDep) -> dict:
    return await _campaign(services).options(ctx)


@router.post(
    "/campaigns/estimate",
    operation_id="estimateCampaign",
    response_model=CampaignEstimate,
    summary="Render plan priced per offered engine with the quota-aware candidate count.",
    responses={k: ERRORS[k] for k in (404, 422, 503)},
)
async def estimate(body: CampaignBriefDraft, ctx: TenantCtx, services: ServicesDep) -> dict:
    return await _campaign(services).estimate(ctx, body)


@router.post(
    "/campaigns/precheck",
    operation_id="precheckCampaignBrief",
    response_model=PrecheckResultV8,
    summary="Deterministic rules pre-check of a (partial) brief; findings follow rule-finding.v1 "
    "and the result carries packVersions, rulesFingerprint and adviceLabel.",
    responses={k: ERRORS[k] for k in (404, 422, 503)},
)
async def precheck(body: CampaignBriefDraft, ctx: TenantCtx, services: ServicesDep) -> dict:
    return await _campaign(services).precheck(ctx, body)


@router.get(
    "/runs/{runId}/campaign",
    operation_id="getCampaignRun",
    response_model=CampaignRunDetail,
    responses={404: ERRORS[404]},
)
async def get_campaign_run(runId: RunIdPath, ctx: TenantCtx, services: ServicesDep) -> dict:  # noqa: N803
    return await _campaign(services).detail(ctx, runId)


@router.post(
    "/runs/{runId}/pick",
    operation_id="pickCandidate",
    status_code=202,
    response_class=Response,
    summary="Submit the pick once while awaited; chips are dropped for demo sessions.",
    responses={
        202: {"description": "Pick accepted"},
        **{k: ERRORS[k] for k in (403, 404, 409, 422)},
    },
)
async def pick(
    runId: RunIdPath,  # noqa: N803
    body: PickRequest,
    ctx: TenantCtx,
    services: ServicesDep,
) -> Response:
    chips = [c.model_dump() for c in body.chips or []]
    await _campaign(services).pick(ctx, runId, body.candidateId, chips)
    return Response(status_code=202)


@router.post(
    "/runs/{runId}/chips",
    operation_id="addReasonChips",
    status_code=204,
    response_class=Response,
    summary="Add reason chips to candidates of a run; refused for demo sessions and replays.",
    responses={204: {"description": "Stored"}, **{k: ERRORS[k] for k in (403, 404, 409)}},
)
async def add_chips(
    runId: RunIdPath,  # noqa: N803
    body: ChipsRequest,
    ctx: TenantCtx,
    services: ServicesDep,
) -> Response:
    await _campaign(services).add_chips(ctx, runId, [c.model_dump() for c in body.chips])
    return Response(status_code=204)


@router.get(
    "/runs/{runId}/candidates/{candidateId}/link",
    operation_id="getCandidateLink",
    response_model=ReadLink,
    responses={404: ERRORS[404]},
)
async def candidate_link(
    runId: RunIdPath,  # noqa: N803
    candidateId: CandidateIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
) -> dict:
    return await _campaign(services).candidate_link(ctx, runId, candidateId)


@router.get("/campaigns/replays", operation_id="listCampaignReplays", response_model=ReplayList)
async def list_replays(ctx: TenantCtx, services: ServicesDep) -> dict:
    return await _campaign(services).list_replays(ctx)


@router.post(
    "/campaigns/replays",
    operation_id="pinCampaignReplay",
    status_code=201,
    response_model=Replay,
    summary="Pin a completed campaign run (owner only, at most 5, refused for demo sessions).",
    responses={k: ERRORS[k] for k in (403, 404, 409)},
)
async def pin_replay(body: PinRequest, ctx: TenantCtx, services: ServicesDep) -> dict:
    return await _campaign(services).pin(ctx, body.runId, body.label)


@router.delete(
    "/campaigns/replays/{replayId}",
    operation_id="unpinCampaignReplay",
    status_code=204,
    response_class=Response,
    responses={204: {"description": "Removed"}, **{k: ERRORS[k] for k in (403, 404)}},
)
async def unpin_replay(replayId: ReplayIdPath, ctx: TenantCtx, services: ServicesDep) -> Response:  # noqa: N803
    await _campaign(services).unpin(ctx, replayId)
    return Response(status_code=204)
