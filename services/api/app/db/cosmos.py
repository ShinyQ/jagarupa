"""Shared Cosmos DB client — one connection for the whole process.

Previously every data-access site created its own ``CosmosClient`` on every call
(``_get_threads_container()`` and friends). That is wasteful (a fresh client per
request) and easy to get wrong. This module owns a single, lazily-created client
that everything reuses:

* Request handlers reach it through the :func:`get_cosmos` FastAPI dependency.
* Startup / background code (agent registry, file-search) calls
  :func:`get_cosmos_gateway` directly.

The client is the sync ``azure.cosmos`` client (kept sync so the file-search
providers and the Agent Framework startup path stay unchanged). Async request
handlers must not call it directly on the event loop — the repository layer
wraps blocking calls in ``asyncio.to_thread`` so the loop stays free.

Swapping to Managed Identity later is a one-line change in :func:`_build_client`
(``credential=DefaultAzureCredential()`` instead of the account key).
"""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from fastapi import HTTPException, Request

from app.core.config import Settings, get_settings

if TYPE_CHECKING:
    from azure.cosmos import ContainerProxy, CosmosClient

logger = logging.getLogger(__name__)

_gateway: CosmosGateway | None = None


class CosmosGateway:
    """Thin wrapper around one shared ``CosmosClient`` + its database handle."""

    def __init__(self, client: CosmosClient, database_name: str) -> None:
        self._client = client
        self._db = client.get_database_client(database_name)

    def container(self, name: str) -> ContainerProxy:
        """Return a container proxy (client-side only — no network call)."""
        return self._db.get_container_client(name)

    def close(self) -> None:
        # The sync CosmosClient exposes close() only in some SDK versions; it is
        # otherwise a context manager. Guard so shutdown never raises.
        closer = getattr(self._client, "close", None)
        if callable(closer):
            closer()


def cosmos_configured(settings: Settings) -> bool:
    """True when the database is enabled and a URL is present.

    A URL alone is enough: with an account key we use key auth, without one we
    fall back to Managed Identity.
    """
    return bool(not settings.skip_database and settings.cosmos_db_url)


def cosmos_uses_managed_identity(settings: Settings) -> bool:
    """True when Cosmos should authenticate via Managed Identity (no key set)."""
    return bool(settings.cosmos_db_url and not settings.cosmos_db_key)


def _build_client(settings: Settings) -> CosmosClient:
    try:
        from azure.cosmos import CosmosClient
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise RuntimeError("azure-cosmos SDK not installed.") from exc

    if settings.cosmos_db_key:
        return CosmosClient(settings.cosmos_db_url, credential=settings.cosmos_db_key)

    # No account key → Managed Identity (AAD). Requires a Cosmos data-plane role
    # assignment (e.g. Built-in Data Contributor) on the app's identity, and
    # containers provisioned out-of-band (Bicep), since data-plane RBAC cannot
    # create containers.
    from azure.identity import DefaultAzureCredential

    logger.info("Cosmos client using Managed Identity (no account key configured).")
    return CosmosClient(settings.cosmos_db_url, credential=DefaultAzureCredential())


def get_cosmos_gateway(settings: Settings | None = None) -> CosmosGateway:
    """Return the process-wide gateway, creating the client on first use.

    Raises ``RuntimeError`` when Cosmos is not configured — callers that need a
    graceful HTTP error should use :func:`get_cosmos` instead.
    """
    global _gateway
    if _gateway is None:
        settings = settings or get_settings()
        if not cosmos_configured(settings):
            raise RuntimeError("Cosmos DB is not configured.")
        _gateway = CosmosGateway(_build_client(settings), settings.cosmos_db_database)
        logger.info("Cosmos client initialised (database=%s).", settings.cosmos_db_database)
    return _gateway


def reset_cosmos_gateway() -> None:
    """Close and drop the shared client (used at shutdown)."""
    global _gateway
    if _gateway is not None:
        try:
            _gateway.close()
        except Exception:  # pragma: no cover - best effort
            logger.warning("Error closing Cosmos client.", exc_info=True)
        _gateway = None


def get_cosmos(request: Request) -> CosmosGateway:  # noqa: ARG001 - FastAPI dependency
    """FastAPI dependency: the shared gateway, or 503 when unconfigured."""
    try:
        return get_cosmos_gateway()
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail="Cosmos DB is not configured.") from exc
