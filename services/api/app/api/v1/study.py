"""Rater endpoints (feature 016 T077, FR-053, FR-054).

No session and no tenant context: the caller is the web tier (verified Entra caller token) acting
for a rater who holds an invite token, sent as `X-JR-Study-Token` and looked up by its SHA-256.
Unknown, malformed, expired, revoked, wrong-study and not-open tokens all get the same
`STUDY_LINK_INVALID`; more than 60 requests per minute per token get `RATE_LIMITED`. Responses
never carry the arm, its label, the engine or a blob path.
"""

from __future__ import annotations

import asyncio
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, ConfigDict, Field

from app.api.deps import ServicesDep
from app.core.caller_auth import bearer, refuse_tool_caller
from app.core.errors import JrError, error_body
from app.eval.studies import get_studies

router = APIRouter(prefix="/study", tags=["study"])

ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (401, 404, 409, 422, 429)
}


async def verified_web_caller(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> None:
    """The web tier's Entra caller token only; no user, tenant or demo headers are read."""
    if credentials is None or not credentials.credentials:
        raise JrError("UNAUTHENTICATED")
    verifier = request.app.state.caller_verifier
    claims = await asyncio.to_thread(verifier.verify, credentials.credentials)
    refuse_tool_caller(request, str(claims.get("oid", "")))


StudyToken = Annotated[
    str | None,
    Header(
        alias="X-JR-Study-Token",
        description="Opaque invite token (43 base64url characters), looked up by SHA-256.",
    ),
]


class _Body(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Stimulus(_Body):
    stimulusId: str
    url: str


class SessionPair(_Body):
    pairId: str
    left: Stimulus
    right: Stimulus
    askLooksAi: list[str]


class Progress(_Body):
    rated: int
    total: int


class StudySession(_Body):
    studyTitle: str
    progress: Progress
    done: bool
    pair: SessionPair | None


class LooksAiAnswer(_Body):
    stimulusId: str = Field(pattern=r"^s-[0-9a-z]{10}$")
    answer: Literal["ai", "real", "unsure"]


class RatingInput(_Body):
    pairId: str = Field(pattern=r"^pr-[0-9a-z]{8}$")
    choice: Literal["left", "right", "tie"]
    looksAi: list[LooksAiAnswer] = Field(max_length=2)
    segment: Literal["umkm_seller", "instagram_user", "other"] | None = None


def _token(services: Any, token: str | None) -> str:
    studies = get_studies(services)
    studies.throttle(token or "")
    return token or ""


@router.get(
    "/session",
    operation_id="getStudySession",
    response_model=StudySession,
    dependencies=[Depends(verified_web_caller)],
    responses={k: ERRORS[k] for k in (401, 404, 429)},
)
async def get_study_session(
    services: ServicesDep, x_jr_study_token: StudyToken = None
) -> StudySession:
    token = _token(services, x_jr_study_token)
    return StudySession.model_validate(await get_studies(services).session(token))


@router.post(
    "/ratings",
    operation_id="submitRating",
    status_code=201,
    response_model=StudySession,
    dependencies=[Depends(verified_web_caller)],
    responses={k: ERRORS[k] for k in (401, 404, 409, 422, 429)},
)
async def submit_rating(
    body: RatingInput, services: ServicesDep, x_jr_study_token: StudyToken = None
) -> StudySession:
    token = _token(services, x_jr_study_token)
    view = await get_studies(services).rate(token, body.model_dump(exclude_none=True))
    return StudySession.model_validate(view)
