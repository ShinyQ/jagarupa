"""Threads API — per-user chat thread metadata.

Endpoints:
    POST   /api/v1/threads              — upsert thread metadata
    GET    /api/v1/threads              — list threads for the current user
    DELETE /api/v1/threads/{thread_id}  — soft-delete a thread record
    GET    /api/v1/threads/{thread_id}/messages — fetch persisted messages
    POST   /api/v1/threads/{thread_id}/messages — upsert one message (rich)

Data access lives in ``app.repositories`` (thread/message repositories over the
shared Cosmos client); handlers stay thin.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict

from app.api.deps import current_user_id
from app.core.config import get_settings
from app.domains.chat.file_search import delete_thread_resources
from app.repositories.message_repository import (
    MessageRepository,
    get_message_repository,
)
from app.repositories.thread_repository import (
    ThreadRepository,
    get_thread_repository,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/threads", tags=["threads"])


# ── Models ────────────────────────────────────────────────────────────────────


class ThreadUpsertRequest(BaseModel):
    id: str
    title: str
    created_at: int  # Unix ms from frontend
    updated_at: int  # Unix ms from frontend
    is_pinned: bool = False
    pinned_at: int | None = None


class ThreadRecord(BaseModel):
    id: str
    user_id: str
    title: str
    created_at: int
    updated_at: int
    is_pinned: bool = False
    pinned_at: int | None = None


class ChatMessageUpsertRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    conversation_id: str | None = None
    role: Literal["user", "assistant"]
    message: str
    timestamp: str
    parent_id: str | None = None
    head_id: str | None = None
    content: list[dict[str, Any]] | None = None
    metadata: dict[str, Any] | None = None
    status: dict[str, Any] | None = None
    attachments: list[dict[str, Any]] | None = None


class ChatMessageRecord(BaseModel):
    id: str
    conversation_id: str
    role: Literal["user", "assistant"]
    message: str
    timestamp: str
    parent_id: str | None = None
    head_id: str | None = None
    content: list[dict[str, Any]] | None = None
    metadata: dict[str, Any] | None = None
    status: dict[str, Any] | None = None
    attachments: list[dict[str, Any]] | None = None


# ── Endpoints ─────────────────────────────────────────────────────────────────


@router.post("", response_model=ThreadRecord, status_code=200)
async def upsert_thread(
    body: ThreadUpsertRequest,
    user_id: str = Depends(current_user_id),
    threads: ThreadRepository = Depends(get_thread_repository),
) -> ThreadRecord:
    """Create or update a thread metadata record for the current user."""
    record = {
        "id": body.id,
        "userId": user_id,
        "title": body.title,
        "createdAt": body.created_at,
        "updatedAt": body.updated_at,
        "isPinned": body.is_pinned,
        "pinnedAt": body.pinned_at,
        "isDeleted": False,
    }

    try:
        await threads.upsert(record)
    except Exception as exc:
        logger.exception("Failed to upsert thread %s", body.id)
        raise HTTPException(status_code=500, detail="Failed to save thread.") from exc

    return ThreadRecord(
        id=record["id"],
        user_id=user_id,
        title=record["title"],
        created_at=record["createdAt"],
        updated_at=record["updatedAt"],
        is_pinned=record["isPinned"],
        pinned_at=record["pinnedAt"],
    )


@router.get("", response_model=list[ThreadRecord])
async def list_threads(
    user_id: str = Depends(current_user_id),
    threads: ThreadRepository = Depends(get_thread_repository),
) -> list[ThreadRecord]:
    """Return all non-deleted threads for the current user."""
    try:
        items = await threads.list_for_user(user_id)
    except Exception as exc:
        logger.exception("Failed to list threads for user %s", user_id)
        raise HTTPException(status_code=500, detail="Failed to fetch threads.") from exc

    return [
        ThreadRecord(
            id=item["id"],
            user_id=item.get("userId", user_id),
            title=item.get("title", ""),
            created_at=item.get("createdAt", 0),
            updated_at=item.get("updatedAt", 0),
            is_pinned=item.get("isPinned", False),
            pinned_at=item.get("pinnedAt"),
        )
        for item in items
    ]


@router.delete("/{thread_id}", status_code=204)
async def delete_thread(
    thread_id: str,
    user_id: str = Depends(current_user_id),
    threads: ThreadRepository = Depends(get_thread_repository),
) -> None:
    """Soft-delete a thread metadata record while preserving analytics history."""
    settings = get_settings()
    try:
        delete_thread_resources(thread_id=thread_id, user_id=user_id, settings=settings)
        existing = await threads.read(thread_id, user_id)
        if existing is None:
            existing = {
                "id": thread_id,
                "userId": user_id,
                "title": "",
                "createdAt": 0,
                "updatedAt": 0,
                "isPinned": False,
                "pinnedAt": None,
            }
        existing["isDeleted"] = True
        existing["deletedAt"] = datetime.now(UTC).isoformat()
        await threads.upsert(existing)
    except Exception as exc:
        # If already deleted / not found, treat as success.
        logger.warning("delete_thread %s: %s", thread_id, exc)


@router.get("/{thread_id}/messages", response_model=list[ChatMessageRecord])
async def get_thread_messages(
    thread_id: str,
    user_id: str = Depends(current_user_id),
    messages: MessageRepository = Depends(get_message_repository),
) -> list[ChatMessageRecord]:
    """Return persisted messages for a thread, ordered by timestamp ascending."""
    try:
        items = await messages.list_for_thread(thread_id, user_id)
    except Exception as exc:
        logger.exception("Failed to fetch messages for thread %s", thread_id)
        raise HTTPException(status_code=500, detail="Failed to fetch messages.") from exc

    return [
        ChatMessageRecord(
            id=item["id"],
            conversation_id=item.get("conversationId", thread_id),
            role=item.get("role", "user"),
            message=item.get("message", ""),
            timestamp=item.get("timestamp", ""),
            parent_id=item.get("parentId"),
            head_id=item.get("headId"),
            content=item.get("content"),
            metadata=item.get("metadata"),
            status=item.get("status"),
            attachments=item.get("attachments"),
        )
        for item in items
    ]


@router.post("/{thread_id}/messages", response_model=ChatMessageRecord, status_code=200)
async def upsert_thread_message(
    thread_id: str,
    body: ChatMessageUpsertRequest,
    user_id: str = Depends(current_user_id),
    messages: MessageRepository = Depends(get_message_repository),
) -> ChatMessageRecord:
    """Upsert one assistant-ui message with branch metadata and rich content.

    This is the single source of truth for chat history persistence — the
    assistant-ui history adapter calls it for every appended message (keyed by
    the stable message id, so retries/regenerations are idempotent).
    """
    record = {
        "id": body.id,
        "conversationId": thread_id,
        "userId": user_id,
        "role": body.role,
        "message": body.message,
        "timestamp": body.timestamp,
        "parentId": body.parent_id,
        "headId": body.head_id,
        "content": body.content,
        "metadata": body.metadata,
        "status": body.status,
        "attachments": body.attachments,
    }

    try:
        await messages.upsert(record)
    except Exception as exc:
        logger.exception("Failed to upsert message %s for thread %s", body.id, thread_id)
        raise HTTPException(status_code=500, detail="Failed to save message.") from exc

    return ChatMessageRecord(
        id=record["id"],
        conversation_id=record["conversationId"],
        role=record["role"],
        message=record["message"],
        timestamp=record["timestamp"],
        parent_id=record["parentId"],
        head_id=record["headId"],
        content=record["content"],
        metadata=record["metadata"],
        status=record["status"],
        attachments=record["attachments"],
    )
