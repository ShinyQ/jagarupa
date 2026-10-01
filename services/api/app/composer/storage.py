"""Composer blobs (T015, data-model section 10).

Container `assets` under the tenant root: `runs/<runId>/composed/<channelId>.<ext>`,
`runs/<runId>/composed/masters/<masterId>-fix<n>.png`, `runs/<runId>/exports/listing-pack-<h8>.zip`.
Refs stored on documents are relative to the tenant root and never carry the tenant id or a URL.
Links are per-blob read-only user delegation SAS of at most 15 minutes, with a download file name.
The official halal mark is a platform file (`assets/platform/marks/halal-bpjph.png`, feature 008).
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Protocol
from urllib.parse import quote

from app.core.errors import JrError
from app.core.ids import iso, utcnow
from app.tenancy.blob_paths import SAS_MAX_MINUTES, BlobLocation, resolve

if TYPE_CHECKING:
    from app.core.config import Settings
    from app.tenancy.context import TenantContext

CONTAINER = "assets"
LINK_MINUTES = SAS_MAX_MINUTES
RUN = r"r-[0-9A-Za-z]{10,40}"
_REF = re.compile(
    rf"^runs/{RUN}/(composed/[a-z][a-z0-9_]{{2,40}}\.(jpg|png)"
    rf"|composed/masters/[A-Za-z0-9_-]{{3,60}}-fix[0-9]\.png"
    rf"|exports/listing-pack-[0-9a-f]{{8}}\.zip)$"
)
MIME = {"jpg": "image/jpeg", "png": "image/png", "zip": "application/zip"}


def composed_ref(run_id: str, channel_id: str, ext: str) -> str:
    return f"runs/{run_id}/composed/{channel_id}.{ext}"


def master_ref(run_id: str, master_id: str, attempt: int) -> str:
    return f"runs/{run_id}/composed/masters/{master_id}-fix{attempt}.png"


def zip_ref(run_id: str, content_hash: str) -> str:
    return f"runs/{run_id}/exports/listing-pack-{content_hash[:8]}.zip"


def run_of(ref: str) -> str | None:
    match = re.match(rf"^runs/({RUN})/", ref or "")
    return match.group(1) if match else None


def location(ctx: TenantContext, ref: str) -> BlobLocation:
    if not _REF.match(ref or ""):
        raise JrError("NOT_FOUND")
    return resolve(ctx, CONTAINER, ref)


def link_expiry() -> str:
    return iso(utcnow() + timedelta(minutes=LINK_MINUTES))


class ComposerStorage(Protocol):
    async def put(self, ctx: TenantContext, ref: str, data: bytes, *, ai: bool) -> None: ...

    async def read(self, ctx: TenantContext, ref: str) -> bytes: ...

    async def read_link(self, ctx: TenantContext, ref: str, file_name: str) -> tuple[str, str]:
        """(url, expiresAt), 15 minutes, `Content-Disposition` with `file_name`."""

    async def read_platform(self, relative: str) -> bytes | None:
        """Platform-owned file (for example the official halal mark); None when absent."""


class AzureComposerStorage:
    """Keyless (DefaultAzureCredential); delegation keys cached like the 003 store."""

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

    async def put(self, ctx: TenantContext, ref: str, data: bytes, *, ai: bool) -> None:
        from azure.storage.blob import ContentSettings

        loc = location(ctx, ref)
        blob = self._client().get_blob_client(loc.container, loc.blob_name)
        await blob.upload_blob(
            data,
            overwrite=True,
            content_settings=ContentSettings(content_type=MIME[ref.rsplit(".", 1)[1]]),
            metadata={"aigenerated": "true" if ai else "false", "source": "jagarupa-composer"},
        )

    async def read(self, ctx: TenantContext, ref: str) -> bytes:
        from azure.core.exceptions import ResourceNotFoundError

        loc = location(ctx, ref)
        blob = self._client().get_blob_client(loc.container, loc.blob_name)
        try:
            stream = await blob.download_blob()
            return await stream.readall()
        except ResourceNotFoundError as exc:
            raise JrError("NOT_FOUND") from exc

    async def read_link(self, ctx: TenantContext, ref: str, file_name: str) -> tuple[str, str]:
        from app.library.storage import account_name_from, sas_key_provider
        from app.tenancy.blob_paths import issue_read_sas

        loc = location(ctx, ref)
        if self._keys is None:
            self._keys = sas_key_provider(self._settings, self._client())
        sas = await issue_read_sas(
            ctx,
            loc,
            account_name=account_name_from(self._settings),
            key_provider=self._keys,
            minutes=LINK_MINUTES,
        )
        base = self._settings.azure_storage_blob_endpoint.rstrip("/")
        del file_name  # the SAS helper signs no content-disposition; the web names the file
        return f"{base}/{loc.container}/{quote(loc.blob_name)}?{sas}", link_expiry()

    async def read_platform(self, relative: str) -> bytes | None:
        from azure.core.exceptions import ResourceNotFoundError

        blob = self._client().get_blob_client(CONTAINER, relative)
        try:
            stream = await blob.download_blob()
            return await stream.readall()
        except ResourceNotFoundError:
            return None

    async def close(self) -> None:
        if self._service is not None:
            await self._service.close()
        if self._credential is not None:
            from app.core.azure_auth import close_credential

            await close_credential(self._credential)
