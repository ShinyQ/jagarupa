"""Data access for the user directory (``user_directory`` container).

The authoritative store of user records (name/email/role/status) for the Users
page. Partitioned by ``/id``. When empty/absent, the users API falls back to
deriving a list from real chat activity.
"""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.db.cosmos import CosmosGateway, get_cosmos


def _is_not_found(exc: Exception) -> bool:
    exc_type = type(exc).__name__
    return "NotFound" in exc_type or "ResourceNotFound" in exc_type


class UserRepository:
    """Read the user directory."""

    def __init__(self, gateway: CosmosGateway, settings: Settings) -> None:
        self._container = gateway.container(settings.cosmos_users_container)

    async def list_users(self) -> list[dict[str, Any]]:
        """All directory users. Returns ``[]`` when the container doesn't exist yet."""

        def _run() -> list[dict[str, Any]]:
            try:
                return list(
                    self._container.query_items(
                        query="SELECT * FROM c",
                        enable_cross_partition_query=True,
                    )
                )
            except Exception as exc:
                if _is_not_found(exc):
                    return []
                raise

        return await asyncio.to_thread(_run)


def get_user_repository(
    gateway: CosmosGateway = Depends(get_cosmos),
) -> UserRepository:
    """FastAPI dependency factory."""
    return UserRepository(gateway, get_settings())
