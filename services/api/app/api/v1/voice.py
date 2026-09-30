"""Voice brief endpoints (feature 015, specs/015-voice-brief/contracts/openapi.voice.yaml).

Thin: every operation calls `VoiceBriefService` or `VoiceConsentService`; tenant and user only
from the verified caller context. The audio upload arrives through the transport-only BFF Route
Handler `app/api/v1/voice-briefs/route.ts`; the body is read into memory with a size cap and never
logged or stored.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Path, Query, Request, Response

from app.api.deps import ServicesDep
from app.core.errors import JrError, error_body
from app.tenancy.context import TenantCtx
from app.voice.models import (
    VOICE_BRIEF_ID_PATTERN,
    ConfirmationsRequest,
    MappingRequest,
    TranscriptAccept,
    VoiceBriefView,
    VoiceConsentRequest,
    VoiceOptionsView,
)

router = APIRouter(tags=["voice"])

VoiceBriefIdPath = Annotated[str, Path(pattern=VOICE_BRIEF_ID_PATTERN)]
AUDIO_MIMES = ("audio/webm", "audio/ogg", "audio/mp4", "audio/mpeg", "audio/wav")


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return {
        code: {
            "description": "Error",
            "content": {"application/json": {"example": error_body("CODE", "")}},
        }
        for code in codes
    }


def _voice(services: Any) -> Any:
    service = getattr(services, "voice", None)
    if service is None:
        raise JrError("VOICE_DISABLED")
    return service


@router.get(
    "/voice/options",
    operation_id="getVoiceOptions",
    response_model=VoiceOptionsView,
    summary="Voice availability for the caller: flag, consent, daily limit, formats, locales.",
)
async def get_options(ctx: TenantCtx, services: ServicesDep) -> dict:
    return await _voice(services).options(ctx)


@router.post(
    "/voice/consent",
    operation_id="acceptVoiceConsent",
    status_code=204,
    response_class=Response,
    summary="Accept the current voice consent version (audited voice.consent_granted).",
    responses={204: {"description": "Accepted"}, **_errors(409, 422)},
)
async def accept_consent(
    body: VoiceConsentRequest, ctx: TenantCtx, services: ServicesDep
) -> Response:
    await _voice(services).consent.accept(ctx, body.version, body.language)
    return Response(status_code=204)


@router.delete(
    "/voice/consent",
    operation_id="withdrawVoiceConsent",
    status_code=204,
    response_class=Response,
    summary="Withdraw voice consent and delete the caller's drafts; refused for demo sessions.",
    responses={204: {"description": "Withdrawn"}, **_errors(403)},
)
async def withdraw_consent(ctx: TenantCtx, services: ServicesDep) -> Response:
    await _voice(services).consent.withdraw(ctx)
    return Response(status_code=204)


@router.post(
    "/voice-briefs",
    operation_id="createVoiceBrief",
    status_code=201,
    response_model=VoiceBriefView,
    response_model_exclude_none=True,
    summary="Upload one recording (raw audio, at most 2 MB, 1 to 61 s), transcribe it keyless "
    "with Azure AI Speech fast transcription, mask phone and email, and screen the transcript "
    "(G1 + rules text scan). Audio is never stored. Idempotent per clientRequestId.",
    responses={
        200: {"description": "Idempotent repeat", "model": VoiceBriefView},
        **_errors(403, 409, 413, 415, 422, 429, 503),
    },
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {m: {"schema": {"type": "string", "format": "binary"}} for m in AUDIO_MIMES},
        }
    },
)
async def create_voice_brief(
    request: Request,
    response: Response,
    ctx: TenantCtx,
    services: ServicesDep,
    locale: Annotated[str, Query(pattern=r"^(id-ID|en-US)$")],
    clientRequestId: Annotated[  # noqa: N803
        str,
        Query(
            pattern=r"^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$"
        ),
    ],
    sample: Annotated[bool, Query()] = False,
    replaces: Annotated[str | None, Query(pattern=VOICE_BRIEF_ID_PATTERN)] = None,
) -> dict:
    voice = _voice(services)
    if not voice.enabled:
        raise JrError("VOICE_DISABLED")
    cap = voice.config.max_bytes
    declared = request.headers.get("content-length")
    if declared and declared.isdigit() and int(declared) > cap:
        raise JrError("VOICE_TOO_LARGE", details={"maxBytes": cap})
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > cap:
            body.clear()
            raise JrError("VOICE_TOO_LARGE", details={"maxBytes": cap})
    try:
        result = await voice.create(
            ctx,
            bytes(body),
            request.headers.get("content-type"),
            locale=locale,
            client_request_id=clientRequestId.lower(),
            sample=sample,
            replaces=replaces,
        )
    finally:
        body.clear()
    response.status_code = 200 if result.repeat else 201
    return result.view


@router.get(
    "/voice-briefs/current",
    operation_id="getCurrentVoiceBrief",
    response_model=VoiceBriefView,
    response_model_exclude_none=True,
    summary="The caller's newest open draft for the resume banner; 404 when none.",
    responses=_errors(404),
)
async def current_voice_brief(ctx: TenantCtx, services: ServicesDep) -> dict:
    return await _voice(services).current(ctx)


@router.get(
    "/voice-briefs/{voiceBriefId}",
    operation_id="getVoiceBrief",
    response_model=VoiceBriefView,
    response_model_exclude_none=True,
    responses=_errors(404),
)
async def get_voice_brief(
    voiceBriefId: VoiceBriefIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
) -> dict:
    return await _voice(services).get(ctx, voiceBriefId)


@router.delete(
    "/voice-briefs/{voiceBriefId}",
    operation_id="discardVoiceBrief",
    status_code=204,
    response_class=Response,
    responses={204: {"description": "Deleted"}, **_errors(404, 409)},
)
async def discard_voice_brief(
    voiceBriefId: VoiceBriefIdPath,  # noqa: N803
    ctx: TenantCtx,
    services: ServicesDep,
) -> Response:
    await _voice(services).discard(ctx, voiceBriefId)
    return Response(status_code=204)


@router.post(
    "/voice-briefs/{voiceBriefId}/transcript",
    operation_id="acceptVoiceTranscript",
    response_model=VoiceBriefView,
    response_model_exclude_none=True,
    summary="Accept the transcript, optionally edited; an edit re-screens and clears the mapping.",
    responses=_errors(404, 409, 422),
)
async def accept_transcript(
    voiceBriefId: VoiceBriefIdPath,  # noqa: N803
    body: TranscriptAccept,
    ctx: TenantCtx,
    services: ServicesDep,
) -> dict:
    return await _voice(services).accept_transcript(ctx, voiceBriefId, body.text)


@router.post(
    "/voice-briefs/{voiceBriefId}/mapping",
    operation_id="mapVoiceBrief",
    response_model=VoiceBriefView,
    response_model_exclude_none=True,
    summary="Run the Brief agent on the screened transcript and return the proposed partial "
    "CampaignBrief with field states and highlights.",
    responses=_errors(404, 409, 422, 502, 503),
)
async def map_voice_brief(
    voiceBriefId: VoiceBriefIdPath,  # noqa: N803
    body: MappingRequest,
    ctx: TenantCtx,
    services: ServicesDep,
) -> dict:
    touched = {t.field: t.value for t in body.touchedFields}
    return await _voice(services).map(ctx, voiceBriefId, touched)


@router.post(
    "/voice-briefs/{voiceBriefId}/confirmations",
    operation_id="confirmVoiceBriefFields",
    response_model=VoiceBriefView,
    response_model_exclude_none=True,
    summary="Record confirmations or edits of highlighted fields.",
    responses=_errors(404, 409, 422),
)
async def confirm_fields(
    voiceBriefId: VoiceBriefIdPath,  # noqa: N803
    body: ConfirmationsRequest,
    ctx: TenantCtx,
    services: ServicesDep,
) -> dict:
    items = [i.model_dump() for i in body.items]
    return await _voice(services).confirm(ctx, voiceBriefId, items)
