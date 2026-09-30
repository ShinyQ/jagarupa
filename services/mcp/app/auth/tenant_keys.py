"""Tenant (connection) keys from Key Vault secrets `mcp-key-<tenantId>` (research R4).

Each secret holds one key or `new,old` during rotation. The map from SHA-256 of each key to its
tenant is refreshed every 5 minutes, so a rotation needs no new revision.
"""

from __future__ import annotations

import hmac
import logging
import time
from collections.abc import Callable
from typing import Any, Protocol

import anyio

from app.auth.keys import key_digest

logger = logging.getLogger(__name__)

REFRESH_SECONDS = 300.0
SECRET_PREFIX = "mcp-key-"


class TenantKeySource(Protocol):
    def load(self, tenant_ids: list[str]) -> dict[str, str]:
        """Return tenantId -> raw secret value for every tenant that could be read."""
        ...


class KeyVaultTenantKeySource:
    def __init__(self, vault_url: str, credential: Any) -> None:
        from azure.keyvault.secrets import SecretClient

        self._client = SecretClient(vault_url=vault_url, credential=credential)

    def load(self, tenant_ids: list[str]) -> dict[str, str]:
        values: dict[str, str] = {}
        for tenant_id in tenant_ids:
            try:
                secret = self._client.get_secret(f"{SECRET_PREFIX}{tenant_id}")
            except Exception:  # noqa: BLE001 - one unreadable tenant must not drop the others
                logger.warning("Tenant key secret for %s could not be read", tenant_id)
                continue
            if secret.value:
                values[tenant_id] = secret.value
        return values


class TenantKeyMap:
    def __init__(
        self,
        source: TenantKeySource | None,
        tenant_ids: list[str],
        *,
        workflow_digests: frozenset[bytes] = frozenset(),
        refresh_seconds: float = REFRESH_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._source = source
        self._tenant_ids = tenant_ids
        self._workflow_digests = workflow_digests
        self.refresh_seconds = refresh_seconds
        self._clock = clock
        self._entries: list[tuple[bytes, str]] = []
        self._loaded_at: float | None = None

    @property
    def enabled(self) -> bool:
        return self._source is not None and bool(self._tenant_ids)

    async def refresh(self) -> None:
        if not self.enabled:
            return
        assert self._source is not None
        try:
            values = await anyio.to_thread.run_sync(self._source.load, list(self._tenant_ids))
        except Exception:  # noqa: BLE001 - keep serving with the previous map
            logger.exception("Tenant key refresh failed; keeping the previous map")
            return
        entries: list[tuple[bytes, str]] = []
        for tenant_id, value in values.items():
            for key in (part.strip() for part in value.split(",")):
                if not key:
                    continue
                digest = key_digest(key)
                if digest in self._workflow_digests:
                    # A key may never be both classes; refuse the tenant mapping.
                    logger.error("Tenant key for %s equals a workflow key; ignored", tenant_id)
                    continue
                entries.append((digest, tenant_id))
        self._entries = entries
        self._loaded_at = self._clock()

    def is_stale(self) -> bool:
        return self._loaded_at is None or self._clock() - self._loaded_at >= self.refresh_seconds

    def lookup(self, presented: str) -> str | None:
        if not presented:
            return None
        digest = key_digest(presented)
        found: str | None = None
        for candidate, tenant_id in self._entries:
            if hmac.compare_digest(digest, candidate):
                found = tenant_id
        return found
