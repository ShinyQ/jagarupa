"""Chat HTTP router — thin adapter over :class:`ChatService`.

Orchestration (agent resolution, message normalization, SSE streaming) lives in
``chat_service.py``; this module only wires HTTP: request headers in, streaming
response out.
"""

from __future__ import annotations

import logging
from collections.abc import AsyncGenerator
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Request
from fastapi.responses import StreamingResponse

from app.api.deps import current_user_id
from app.core.config import Settings, get_settings
from app.repositories.usage_repository import try_build_usage_repository

from .agent_registry import AgentRegistry
from .chat_service import ChatService
from .request_context import reset_chat_request_context, set_chat_request_context
from .schemas import (
    AgentSummary,
    Capabilities,
    ChatRequest,
    FileSearchCapabilities,
    MultimodalCapabilities,
)

logger = logging.getLogger(__name__)

router = APIRouter()


def _get_registry(request: Request) -> AgentRegistry | None:
    return getattr(request.app.state, "agent_registry", None)


@router.post("/chat")
async def chat_endpoint(
    request: Request,
    chat_request: ChatRequest,
    user_id: str = Depends(current_user_id),
    user_email: Annotated[str, Header(alias="X-User-Email")] = "",
    settings: Settings = Depends(get_settings),
) -> StreamingResponse:
    """Chat endpoint that streams agent responses as SSE events."""
    registry = _get_registry(request)
    service = ChatService(settings, usage_repo=try_build_usage_repository())

    agent = service.resolve_agent(chat_request, registry)  # may raise 400

    context_token = set_chat_request_context(thread_id=chat_request.thread_id, user_id=user_id)

    async def stream_with_context() -> AsyncGenerator[str, None]:
        try:
            async for chunk in service.stream(
                agent, chat_request, user_id=user_id, user_email=user_email
            ):
                yield chunk
        finally:
            reset_chat_request_context(context_token)

    return StreamingResponse(
        stream_with_context(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get("/agents", response_model=list[AgentSummary])
async def list_agents(request: Request) -> list[AgentSummary]:
    """Return metadata for every agent known to the registry."""
    registry = _get_registry(request)
    if registry is None:
        return []
    return registry.list()


@router.get("/capabilities", response_model=Capabilities)
async def get_capabilities(
    settings: Settings = Depends(get_settings),
) -> Capabilities:
    """Expose runtime feature flags (e.g. multimodal) for the frontend."""
    return Capabilities(
        multimodal=MultimodalCapabilities(
            enabled=settings.multimodal_enabled,
            maxSizeMb=settings.max_attachment_size_mb,
            allowedMimeTypes=settings.allowed_mime_type_list,
        ),
        fileSearch=FileSearchCapabilities(
            enabled=settings.file_search_is_configured,
            allowedMimeTypes=settings.file_search_allowed_mime_type_list,
            maxSizeMb=settings.max_attachment_size_mb,
            maxFilesPerThread=settings.max_thread_file_items,
        ),
    )
