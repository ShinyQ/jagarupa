"""Data access for persisted chat messages (``chat_history`` container).

Partitioned by ``/conversationId`` (== the thread id). All blocking Cosmos calls
run in a worker thread via ``asyncio.to_thread``.
"""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.db.cosmos import CosmosGateway, get_cosmos

_LIST_QUERY = (
    "SELECT * FROM c WHERE c.conversationId = @cid"
    " AND c.userId = @uid ORDER BY c.timestamp ASC"
)


def _is_not_found(exc: Exception) -> bool:
    exc_type = type(exc).__name__
    return "NotFound" in exc_type or "ResourceNotFound" in exc_type


class MessageRepository:
    """Read/write individual chat messages within a thread."""

    def __init__(self, gateway: CosmosGateway, settings: Settings) -> None:
        self._container = gateway.container(settings.cosmos_chat_container)

    async def list_for_thread(
        self, thread_id: str, user_id: str
    ) -> list[dict[str, Any]]:
        """Return messages for a thread ordered by timestamp ascending.

        Returns ``[]`` when the thread/partition does not exist yet.
        """

        def _query() -> list[dict[str, Any]]:
            try:
                return list(
                    self._container.query_items(
                        query=_LIST_QUERY,
                        parameters=[
                            {"name": "@cid", "value": thread_id},
                            {"name": "@uid", "value": user_id},
                        ],
                        partition_key=thread_id,
                    )
                )
            except Exception as exc:
                if _is_not_found(exc):
                    return []
                raise

        return await asyncio.to_thread(_query)

    async def upsert(self, record: dict[str, Any]) -> None:
        await asyncio.to_thread(self._container.upsert_item, record)


def get_message_repository(
    gateway: CosmosGateway = Depends(get_cosmos),
) -> MessageRepository:
    """FastAPI dependency factory — swap for a fake in tests."""
    return MessageRepository(gateway, get_settings())
