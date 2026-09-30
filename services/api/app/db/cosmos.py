"""Keyless async Cosmos DB access (managed identity via DefaultAzureCredential).

Container layout (data-model.md, research R5). Tenant-owned containers use hierarchical partition
keys that start at `/tenantId`; `events` is partitioned by `/runId` with a 7 day TTL.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from app.core.config import Settings

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy, CosmosClient

logger = logging.getLogger(__name__)

EVENTS_TTL_SECONDS = 604800


@dataclass(frozen=True)
class ContainerSpec:
    key: str
    paths: tuple[str, ...]
    ttl: int | None = None

    @property
    def hierarchical(self) -> bool:
        return len(self.paths) > 1


CONTAINER_SPECS: tuple[ContainerSpec, ...] = (
    ContainerSpec("tenants", ("/tenantId",)),
    ContainerSpec("users", ("/userId",)),
    ContainerSpec("runs", ("/tenantId", "/id")),
    ContainerSpec("events", ("/runId",), EVENTS_TTL_SECONDS),
    ContainerSpec("usage_ledger", ("/tenantId", "/id")),
    ContainerSpec("audit", ("/tenantId", "/id")),
    ContainerSpec("assets", ("/tenantId", "/id")),
    ContainerSpec("brands", ("/tenantId", "/id")),
    ContainerSpec("voice_briefs", ("/tenantId", "/id"), 86400),
    ContainerSpec("rules_packs", ("/tenantId", "/id")),
    ContainerSpec("approvals", ("/tenantId", "/id")),
)


def container_name(settings: Settings, key: str) -> str:
    return getattr(settings, f"cosmos_container_{key}")


def hpk(tenant_id: str, item_id: str) -> list[str]:
    """Full hierarchical partition key value for `/tenantId,/id` containers."""
    return [tenant_id, item_id]


def clean(doc: dict[str, Any]) -> dict[str, Any]:
    """Drop Cosmos system properties except `_etag`."""
    return {k: v for k, v in doc.items() if not k.startswith("_") or k == "_etag"}


class CosmosDb:
    """One shared async client and container handles for the process."""

    def __init__(self, client: CosmosClient, credential: Any, settings: Settings) -> None:
        self._client = client
        self._credential = credential
        db = client.get_database_client(settings.azure_cosmos_database)
        self.containers: dict[str, ContainerProxy] = {
            spec.key: db.get_container_client(container_name(settings, spec.key))
            for spec in CONTAINER_SPECS
        }

    @classmethod
    def connect(cls, settings: Settings) -> CosmosDb:
        from azure.cosmos.aio import CosmosClient
        from azure.identity.aio import DefaultAzureCredential

        credential = DefaultAzureCredential()
        client = CosmosClient(settings.azure_cosmos_endpoint, credential=credential)
        logger.info("Cosmos client ready (database=%s, keyless)", settings.azure_cosmos_database)
        return cls(client, credential, settings)

    def __getitem__(self, key: str) -> ContainerProxy:
        return self.containers[key]

    async def close(self) -> None:
        await self._client.close()
        closer = getattr(self._credential, "close", None)
        if closer is not None:
            await closer()
