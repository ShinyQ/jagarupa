"""File-search tool: query documents uploaded within the current chat thread."""

from __future__ import annotations

import logging
from typing import Annotated

from agent_framework import tool
from pydantic import Field

from app.core.config import get_settings

from ..file_search import search_thread_files
from ..request_context import get_chat_request_context

_logger = logging.getLogger(__name__)


@tool
def search_uploaded_thread_files(
    query: Annotated[
        str,
        Field(
            description=(
                "Question or query about files uploaded in the current chat thread."
            )
        ),
    ],
    top_k: Annotated[
        int,
        Field(description="Maximum number of relevant document matches.", ge=1, le=10),
    ] = 5,
) -> str:
    """Search documents uploaded in the current chat thread using Foundry file search."""
    ctx = get_chat_request_context()
    if not ctx.thread_id or not ctx.user_id:
        return "Thread file search is unavailable because chat context is missing."

    settings = get_settings()
    try:
        result = search_thread_files(
            thread_id=ctx.thread_id,
            user_id=ctx.user_id,
            query=query,
            settings=settings,
            top_k=top_k,
        )
    except Exception as exc:
        _logger.exception("search_uploaded_thread_files failed")
        return f"Uploaded thread file search error: {exc}"

    if not result.text.strip():
        return "No relevant information found in uploaded thread files."
    return result.text
