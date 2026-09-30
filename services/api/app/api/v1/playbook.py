""" "Tanya aturan" streaming endpoint (008 T069, FR-077, FR-078).

Thin transport: admission (length, rate limits, G1) runs before the stream so refusals keep the
frozen error envelope (422 `ASK_INPUT_BLOCKED`, 429 `ASK_RATE_LIMITED`, 503 `ASK_UNAVAILABLE`);
then `playbook-ask-event.v1` payloads stream as SSE (event name = type). Not resumable (no ids,
no retry) and never persisted. Reached only through the BFF `app/api/v1/playbook/ask/route.ts`.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter
from sse_starlette import EventSourceResponse, ServerSentEvent

from app.api.deps import ServicesDep
from app.core.errors import JrError, error_body
from app.rules.playbook.ask.service import PlaybookAskRequest
from app.tenancy.context import TenantCtx

router = APIRouter(tags=["playbook"])

ERRORS = {
    code: {
        "description": "Error",
        "content": {"application/json": {"example": error_body("CODE", "")}},
    }
    for code in (422, 429, 503)
}


def _sse(event: dict[str, Any]) -> ServerSentEvent:
    return ServerSentEvent(data=json.dumps(event, separators=(",", ":")), event=event["type"])


@router.post(
    "/playbook/ask",
    operation_id="askPlaybook",
    summary="Tanya aturan: streamed cited answer from the UMKM playbook",
    responses={
        200: {
            "description": "Event stream; data = playbook-ask-event.v1",
            "content": {"text/event-stream": {"schema": {"type": "string"}}},
        },
        **ERRORS,
    },
)
async def ask_playbook(body: PlaybookAskRequest, ctx: TenantCtx, services: ServicesDep):
    service = getattr(services, "playbook_ask", None)
    if service is None:
        raise JrError("ASK_UNAVAILABLE")
    plan = await service.admit(ctx, body)

    async def generate() -> AsyncIterator[ServerSentEvent]:
        async for event in service.stream(ctx, plan):
            yield _sse(event)

    return EventSourceResponse(generate(), ping=15)
