"""Data access for per-user chat thread metadata (``thread_metadata`` container).

Partitioned by ``/userId``. All blocking Cosmos calls run in a worker thread via
``asyncio.to_thread`` so async request handlers never block the event loop.
"""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.db.cosmos import CosmosGateway, get_cosmos

_LIST_QUERY = (
    "SELECT * FROM c WHERE c.userId = @uid"
    " AND (NOT IS_DEFINED(c.isDeleted) OR c.isDeleted = false)"
    " ORDER BY c.updatedAt DESC"
)


class ThreadRepository:
    """Read/write thread metadata records."""

    def __init__(self, gateway: CosmosGateway, settings: Settings) -> None:
        self._container = gateway.container(settings.cosmos_threads_container)

    async def upsert(self, record: dict[str, Any]) -> None:
        await asyncio.to_thread(self._container.upsert_item, record)

    async def list_for_user(self, user_id: str) -> list[dict[str, Any]]:
        def _query() -> list[dict[str, Any]]:
            return list(
                self._container.query_items(
                    query=_LIST_QUERY,
                    parameters=[{"name": "@uid", "value": user_id}],
                    partition_key=user_id,
                )
            )

        return await asyncio.to_thread(_query)

    async def read(self, thread_id: str, user_id: str) -> dict[str, Any] | None:
        def _read() -> dict[str, Any] | None:
            try:
                return self._container.read_item(item=thread_id, partition_key=user_id)
            except Exception:  # CosmosResourceNotFoundError and friends
                return None

        return await asyncio.to_thread(_read)


def get_thread_repository(
    gateway: CosmosGateway = Depends(get_cosmos),
) -> ThreadRepository:
    """FastAPI dependency factory — swap for a fake in tests."""
    return ThreadRepository(gateway, get_settings())
