"""Platform eval blobs (feature 016): container `assets`, non-tenant prefix `platform/eval/`
(`golden/<version>/photos/`, `runs/<evalRunId>/results.jsonl`, studies, red-team detail) and
`platform/calibration/`. Keyless (DefaultAzureCredential). Eval tenant outputs are read through the
tenant-scoped composer storage, never through this store."""

from __future__ import annotations

import re
from typing import TYPE_CHECKING, Any, Protocol

from app.core.errors import JrError

if TYPE_CHECKING:
    from app.core.config import Settings

CONTAINER = "assets"
_PLATFORM = re.compile(r"^platform/(eval|calibration)/[A-Za-z0-9._/-]+$")


def check_platform_path(relative: str) -> str:
    if not _PLATFORM.match(relative or "") or ".." in relative.split("/"):
        raise JrError("VALIDATION_ERROR", details={"fields": {"path": "invalid platform path"}})
    return relative


class EvalBlobStore(Protocol):
    async def put(self, relative: str, data: bytes, content_type: str) -> None: ...

    async def read(self, relative: str) -> bytes | None: ...


class AzureEvalBlobStore:
    def __init__(self, settings: Settings, service: Any = None) -> None:
        self._settings = settings
        self._service = service
        self._credential: Any = None
        self._keys: Any = None

    def _client(self) -> Any:
        if self._service is None:
            if not self._settings.azure_storage_blob_endpoint:
                raise JrError("INTERNAL_ERROR", "AZURE_STORAGE_BLOB_ENDPOINT is not set.")
            from azure.identity.aio import DefaultAzureCredential
            from azure.storage.blob.aio import BlobServiceClient

            self._credential = DefaultAzureCredential()
            self._service = BlobServiceClient(
                self._settings.azure_storage_blob_endpoint, credential=self._credential
            )
        return self._service

    async def put(self, relative: str, data: bytes, content_type: str) -> None:
        from azure.storage.blob import ContentSettings

        blob = self._client().get_blob_client(CONTAINER, check_platform_path(relative))
        await blob.upload_blob(
            data, overwrite=True, content_settings=ContentSettings(content_type=content_type)
        )

    async def read(self, relative: str) -> bytes | None:
        from azure.core.exceptions import ResourceNotFoundError

        blob = self._client().get_blob_client(CONTAINER, check_platform_path(relative))
        try:
            stream = await blob.download_blob()
            return await stream.readall()
        except ResourceNotFoundError:
            return None

    async def read_link(self, relative: str, minutes: int = 10) -> str:
        """Per-blob read-only user delegation SAS (at most 15 minutes) for one platform blob."""
        from datetime import timedelta
        from urllib.parse import quote

        from azure.storage.blob import BlobSasPermissions, generate_blob_sas

        from app.core.ids import utcnow
        from app.library.storage import _CachedKeyProvider, account_name_from

        rel = check_platform_path(relative)
        if self._keys is None:
            self._keys = _CachedKeyProvider(self._client())
        start = utcnow() - timedelta(minutes=1)
        expiry = utcnow() + timedelta(minutes=max(1, min(minutes, 15)))
        key = await self._keys.get_user_delegation_key(start, expiry)
        sas = generate_blob_sas(
            account_name=account_name_from(self._settings),
            container_name=CONTAINER,
            blob_name=rel,
            user_delegation_key=key,
            permission=BlobSasPermissions(read=True),
            start=start,
            expiry=expiry,
        )
        base = self._settings.azure_storage_blob_endpoint.rstrip("/")
        return f"{base}/{CONTAINER}/{quote(rel)}?{sas}"

    async def close(self) -> None:
        if self._service is not None:
            await self._service.close()
        if self._credential is not None:
            await self._credential.close()
