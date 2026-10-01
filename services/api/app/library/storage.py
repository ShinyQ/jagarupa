"""Blob storage adapter for the library slice (keyless, DefaultAzureCredential).

Blob names always come from `app.tenancy.blob_paths.resolve(ctx, container, relative)`:
`<container>/<tenantId>/library/<assetId>/<name>`. Reads and read links check the tenant prefix
first (`assert_owned`). Read links are per-blob user delegation SAS, at most 15 minutes; the
delegation key is cached for a few minutes so a grid of thumbnails costs one key request.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any
from urllib.parse import quote, urlparse

from app.core.config import Settings
from app.core.errors import JrError
from app.core.ids import iso, utcnow
from app.library.models import FileRef, LibraryAsset, ReadLinks
from app.tenancy.blob_paths import (
    SAS_MAX_MINUTES,
    BlobLocation,
    assert_owned,
    issue_read_sas,
    resolve,
)

if TYPE_CHECKING:
    from app.library.ports import LibraryBlobStore
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

LIBRARY_CONTAINERS = ("originals", "library", "cutouts")
_KEY_LIFETIME = timedelta(minutes=60)
_KEY_REUSE = timedelta(minutes=30)


def account_name_from(settings: Settings) -> str:
    if settings.azure_storage_account_name:
        return settings.azure_storage_account_name
    host = urlparse(settings.azure_storage_blob_endpoint).hostname or ""
    return host.split(".")[0]


def sas_key_provider(settings: Settings, service: Any) -> Any:
    """Per-blob SAS signer: cached user delegation key, or the account key in keys mode."""
    if settings.keys_mode:
        from app.core.azure_auth import storage_account_key
        from app.tenancy.blob_paths import SharedKeySigner

        return SharedKeySigner(storage_account_key(settings))
    return _CachedKeyProvider(service)


class _CachedKeyProvider:
    """Hands `issue_read_sas` a delegation key valid well past any 15 minute SAS."""

    def __init__(self, service: Any) -> None:
        self._service = service
        self._key: Any = None
        self._fetched: datetime | None = None
        self._lock = asyncio.Lock()

    async def get_user_delegation_key(self, key_start_time, key_expiry_time):  # noqa: ARG002
        async with self._lock:
            now = utcnow()
            if self._key is None or self._fetched is None or now - self._fetched > _KEY_REUSE:
                self._key = await self._service.get_user_delegation_key(
                    now - timedelta(minutes=1), now + _KEY_LIFETIME
                )
                self._fetched = now
            return self._key


class BlobLibraryStore:
    def __init__(self, settings: Settings, service: Any = None) -> None:
        self._settings = settings
        self._service = service
        self._credential: Any = None
        self._keys: Any = None

    def _client(self) -> Any:
        if self._service is None:
            if not self._settings.azure_storage_blob_endpoint:
                raise JrError("INTERNAL_ERROR", "AZURE_STORAGE_BLOB_ENDPOINT is not set.")
            from azure.storage.blob.aio import BlobServiceClient

            from app.core.azure_auth import blob_credential

            self._credential = blob_credential(self._settings)
            self._service = BlobServiceClient(
                self._settings.azure_storage_blob_endpoint, credential=self._credential
            )
        return self._service

    async def put(
        self, ctx: TenantContext, container: str, relative: str, data: bytes, mime: str
    ) -> FileRef:
        from azure.storage.blob import ContentSettings

        loc = resolve(ctx, container, relative)
        blob = self._client().get_blob_client(loc.container, loc.blob_name)
        await blob.upload_blob(
            data, overwrite=True, content_settings=ContentSettings(content_type=mime)
        )
        return FileRef(container=loc.container, blob=loc.blob_name, mime=mime, bytes=len(data))

    async def get(self, ctx: TenantContext, ref: FileRef) -> bytes:
        from azure.core.exceptions import ResourceNotFoundError

        loc = BlobLocation(ref.container, ref.blob)
        assert_owned(ctx, loc)
        blob = self._client().get_blob_client(loc.container, loc.blob_name)
        try:
            stream = await blob.download_blob()
            return await stream.readall()
        except ResourceNotFoundError as exc:
            raise JrError("NOT_FOUND") from exc

    async def delete_asset_files(self, ctx: TenantContext, asset_id: str) -> int:
        from azure.core.exceptions import ResourceNotFoundError

        deleted = 0
        service = self._client()
        for container in LIBRARY_CONTAINERS:
            prefix = resolve(ctx, container, f"library/{asset_id}").blob_name + "/"
            client = service.get_container_client(container)
            async for item in client.list_blobs(name_starts_with=prefix):
                try:
                    await client.delete_blob(item.name, delete_snapshots="include")
                    deleted += 1
                except ResourceNotFoundError:
                    continue
        return deleted

    async def read_link(self, ctx: TenantContext, ref: FileRef, minutes: int = 15) -> str:
        loc = BlobLocation(ref.container, ref.blob)
        assert_owned(ctx, loc)
        if self._keys is None:
            self._keys = sas_key_provider(self._settings, self._client())
        sas = await issue_read_sas(
            ctx,
            loc,
            account_name=account_name_from(self._settings),
            key_provider=self._keys,
            minutes=minutes,
        )
        base = self._settings.azure_storage_blob_endpoint.rstrip("/")
        return f"{base}/{loc.container}/{quote(loc.blob_name)}?{sas}"

    async def close(self) -> None:
        if self._service is not None:
            await self._service.close()
        if self._credential is not None:
            from app.core.azure_auth import close_credential

            await close_credential(self._credential)


def linkable(asset: LibraryAsset) -> bool:
    """FR-038: no links for quarantined or deleted assets."""
    return (
        asset.status not in ("quarantined", "deleted")
        and asset.safety.status != "quarantined"
        and asset.purgeState == "none"
    )


def links_expire_at(minutes: int = SAS_MAX_MINUTES) -> str:
    return iso(utcnow() + timedelta(minutes=minutes))


async def thumb_link(
    blobs: LibraryBlobStore, ctx: TenantContext, asset: LibraryAsset
) -> str | None:
    if not linkable(asset) or asset.files.thumb is None:
        return None
    try:
        return await blobs.read_link(ctx, asset.files.thumb)
    except JrError:
        return None


async def read_links(
    blobs: LibraryBlobStore, ctx: TenantContext, asset: LibraryAsset
) -> ReadLinks | None:
    """Links for thumb, working copy, original and cutout; None for quarantined or deleted."""
    if not linkable(asset):
        return None
    refs = {
        "thumb": asset.files.thumb,
        "working": asset.files.working,
        "original": asset.files.original,
        "cutout": asset.cutout.file,
    }
    links: dict[str, str | None] = {}
    for name, ref in refs.items():
        links[name] = await blobs.read_link(ctx, ref) if ref is not None else None
    return ReadLinks(**links, expiresAt=links_expire_at())
