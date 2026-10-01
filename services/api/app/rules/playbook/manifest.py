"""Playbook manifest (`playbooks/umkm/manifest.json`, data-model 12, research R23).

`{playbookVersion: "pb-YYYYMMDD-<8 hex>", files: [{path, sha256}], publishedAt}` uploaded by the
postprovision step 55-umkm-playbook. The api reads only `playbookVersion` (and the file list to
validate citations) and caches it for 5 minutes; the guidance cache is keyed by that version.
"""

from __future__ import annotations

import asyncio
import json
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from app.rules.playbook.models import VERSION, PlaybookUnavailable

MANIFEST_TTL_SECONDS = 300.0


class ManifestReader(Protocol):
    async def read(self) -> Mapping[str, Any]: ...


@dataclass(frozen=True)
class Manifest:
    version: str
    files: frozenset[str]

    @classmethod
    def parse(cls, data: Mapping[str, Any]) -> Manifest:
        version = str(data.get("playbookVersion") or "")
        if not VERSION.match(version):
            raise PlaybookUnavailable("manifest_invalid")
        files = frozenset(
            str(item.get("path"))
            for item in data.get("files") or []
            if isinstance(item, Mapping) and item.get("path")
        )
        return cls(version=version, files=files)


class BlobManifestReader:
    """Reads the manifest blob with the api managed identity (keyless)."""

    def __init__(
        self, blob_endpoint: str, container: str, blob: str, credential: Any = None
    ) -> None:
        if not blob_endpoint:
            raise RuntimeError("AZURE_STORAGE_BLOB_ENDPOINT is not configured")
        self._endpoint = blob_endpoint
        self._container = container
        self._blob = blob
        self._credential = credential
        self._service: Any = None

    async def read(self) -> Mapping[str, Any]:
        if self._service is None:
            from azure.storage.blob.aio import BlobServiceClient

            if self._credential is None:
                from app.core.azure_auth import blob_credential

                self._credential = blob_credential()
            self._service = BlobServiceClient(self._endpoint, credential=self._credential)
        blob = self._service.get_blob_client(self._container, self._blob)
        stream = await blob.download_blob()
        return json.loads(await stream.readall())

    async def close(self) -> None:
        if self._service is not None:
            await self._service.close()
        if self._credential is not None:
            from app.core.azure_auth import close_credential

            await close_credential(self._credential)


class ManifestCache:
    def __init__(
        self,
        reader: ManifestReader,
        *,
        ttl: float = MANIFEST_TTL_SECONDS,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.reader = reader
        self.ttl = ttl
        self.clock = clock
        self._value: Manifest | None = None
        self._at = 0.0
        self._lock = asyncio.Lock()

    async def get(self) -> Manifest:
        """Cached manifest; raises `PlaybookUnavailable` when it cannot be read."""
        now = self.clock()
        if self._value is not None and now - self._at < self.ttl:
            return self._value
        async with self._lock:
            now = self.clock()
            if self._value is not None and now - self._at < self.ttl:
                return self._value
            try:
                data = await self.reader.read()
            except PlaybookUnavailable:
                raise
            except Exception as exc:  # noqa: BLE001 - any read error degrades guidance
                raise PlaybookUnavailable("manifest_unreadable") from exc
            self._value = Manifest.parse(data)
            self._at = now
            return self._value

    async def version(self) -> str:
        return (await self.get()).version

    async def close(self) -> None:
        closer = getattr(self.reader, "close", None)
        if closer is not None:
            await closer()
