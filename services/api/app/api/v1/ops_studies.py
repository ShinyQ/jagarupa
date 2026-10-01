"""Operator preference study endpoints (feature 016 T077, FR-051 to FR-057).

Behind `require_platform_ops` (registered in the v1 router); no operation accepts a tenant id.
Study documents, invites and stimuli live only in `_platform` and `platform/eval/studies/`.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, File, Path, Request, UploadFile
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import ServicesDep
from app.core.errors import JrError, error_body
from app.eval.ops_guard import OpsCtx
from app.eval.studies import MAX_STIMULUS_BYTES, get_studies

router = APIRouter(prefix="/ops/studies", tags=["ops-studies"])

StudyIdPath = Annotated[str, Path(pattern=r"^[0-9A-Za-z_-]{3,80}$")]
BriefIdPath = Annotated[str, Path(pattern=r"^GB-[0-9]{2}$")]
RaterIdPath = Annotated[str, Path(pattern=r"^r-[0-9a-z]{8}$")]
ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (403, 404, 409, 413, 422)
}


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CreateStudy(_Body):
    title: str = Field(min_length=1, max_length=80)
    sourceEvalRunId: str = Field(pattern=r"^[0-9A-Za-z_-]{6,60}$")


class StudySummary(_Body):
    studyId: str
    title: str
    state: str
    raters: int
    completedRaters: int
    sufficient: bool


class StudyList(_Body):
    items: list[StudySummary]


class IssueInvites(_Body):
    count: int = Field(ge=1, le=30)
    validDays: int | None = Field(default=None, ge=1, le=30)


class IssuedInvite(_Body):
    raterId: str
    link: str
    expiresAt: str


class IssuedInvites(_Body):
    invites: list[IssuedInvite]


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return {c: ERRORS[c] for c in (403, *codes)}


@router.get("", operation_id="listStudies", response_model=StudyList, responses=_errors())
async def list_studies(ops: OpsCtx, services: ServicesDep) -> StudyList:
    del ops
    items = await get_studies(services).list()
    return StudyList(items=[StudySummary.model_validate(i) for i in items])


@router.post("", operation_id="createStudy", status_code=201, responses=_errors(404, 422))
async def create_study(body: CreateStudy, ops: OpsCtx, services: ServicesDep) -> dict[str, Any]:
    doc = await get_studies(services).create(body.title, body.sourceEvalRunId, ops.user_id)
    return {"studyId": doc["studyId"], "state": doc["state"]}


@router.get(
    "/{studyId}",
    operation_id="getStudy",
    summary="preference-study.v1 document with 10 minute stimulus read links and invite states "
    "(never the token hashes).",
    responses=_errors(404),
)
async def get_study(
    studyId: StudyIdPath,  # noqa: N803
    ops: OpsCtx,
    services: ServicesDep,
) -> dict[str, Any]:
    del ops
    return await get_studies(services).view(studyId)


@router.post(
    "/{studyId}/baseline",
    operation_id="generateRawBaseline",
    status_code=202,
    summary="Starts one eval_baseline run per brief without a raw stimulus (gpt-image-2, "
    "quality medium, naive prompt).",
    responses=_errors(404, 409),
)
async def generate_raw_baseline(
    studyId: StudyIdPath,  # noqa: N803
    ops: OpsCtx,
    services: ServicesDep,
) -> dict[str, Any]:
    return await get_studies(services).start_baseline(studyId, ops.user_id)


@router.put(
    "/{studyId}/canva/{briefId}",
    operation_id="uploadCanvaStimulus",
    responses=_errors(404, 409, 413, 422),
)
async def upload_canva_stimulus(
    studyId: StudyIdPath,  # noqa: N803
    briefId: BriefIdPath,  # noqa: N803
    request: Request,
    ops: OpsCtx,
    services: ServicesDep,
    file: Annotated[UploadFile, File()],
) -> dict[str, Any]:
    del ops
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > MAX_STIMULUS_BYTES + 65536:
        raise JrError("STIMULUS_TOO_LARGE")
    data = await file.read(MAX_STIMULUS_BYTES + 1)
    if len(data) > MAX_STIMULUS_BYTES:
        raise JrError("STIMULUS_TOO_LARGE")
    return await get_studies(services).upload_canva(studyId, briefId, data)


@router.post("/{studyId}/open", operation_id="openStudy", responses=_errors(404, 409, 422))
async def open_study(
    studyId: StudyIdPath,  # noqa: N803
    ops: OpsCtx,
    services: ServicesDep,
) -> dict[str, Any]:
    return await get_studies(services).open(studyId, ops.user_id)


@router.post("/{studyId}/close", operation_id="closeStudy", responses=_errors(404, 422))
async def close_study(
    studyId: StudyIdPath,  # noqa: N803
    ops: OpsCtx,
    services: ServicesDep,
) -> dict[str, Any]:
    return await get_studies(services).close(studyId, ops.user_id)


@router.post(
    "/{studyId}/invites",
    operation_id="issueInvites",
    status_code=201,
    response_model=IssuedInvites,
    summary="Invite links are returned once; only the SHA-256 of each token is stored.",
    responses=_errors(404, 422),
)
async def issue_invites(
    studyId: StudyIdPath,  # noqa: N803
    body: IssueInvites,
    ops: OpsCtx,
    services: ServicesDep,
) -> IssuedInvites:
    issued = await get_studies(services).issue_invites(
        studyId, body.count, body.validDays, ops.user_id
    )
    return IssuedInvites.model_validate(issued)


@router.post(
    "/{studyId}/invites/{raterId}/revoke",
    operation_id="revokeInvite",
    responses=_errors(404),
)
async def revoke_invite(
    studyId: StudyIdPath,  # noqa: N803
    raterId: RaterIdPath,  # noqa: N803
    ops: OpsCtx,
    services: ServicesDep,
) -> dict[str, Any]:
    return await get_studies(services).revoke(studyId, raterId, ops.user_id)
