"""Candidate blobs (T015, FR-036).

Candidates and composites live in container `assets` under
`<tenantId>/runs/<runId>/candidates/<candidateId>.<ext>` (001 path helper, Indonesia Central).
Refs handed to events and documents are relative to the tenant root (`runs/<runId>/...`) and never
carry the tenant id or a URL. Reads check the tenant prefix first; links are per-blob read-only
user delegation SAS of at most 15 minutes. Raw generations (005) are read from `raw-generations`.
"""

from __future__ import annotations

import re
from datetime import timedelta
from typing import TYPE_CHECKING, Any, Protocol
from urllib.parse import quote

from app.core.errors import JrError
from app.core.ids import iso, utcnow
from app.tenancy.blob_paths import SAS_MAX_MINUTES, BlobLocation, assert_owned, resolve

if TYPE_CHECKING:
    from app.core.config import Settings
    from app.tenancy.context import TenantContext

CONTAINER = "assets"
GENERATIONS_CONTAINER = "raw-generations"
LINK_MINUTES = SAS_MAX_MINUTES
_EXT = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
_REF = re.compile(r"^runs/r-[0-9A-Za-z]{10,40}/candidates/cand-[0-9A-Za-z]{10,40}\.(jpg|png|webp)$")


def candidate_relative(run_id: str, candidate_id: str, mime: str) -> str:
    ext = _EXT.get(mime)
    if ext is None:
        raise ValueError(f"unsupported candidate mime {mime}")
    return f"runs/{run_id}/candidates/{candidate_id}.{ext}"


def location(ctx: TenantContext, ref: str) -> BlobLocation:
    """Blob location of a candidate ref; refs outside the candidate layout are not found."""
    if not _REF.match(ref or ""):
        raise JrError("NOT_FOUND")
    return resolve(ctx, CONTAINER, ref)


def link_expiry() -> str:
    return iso(utcnow() + timedelta(minutes=LINK_MINUTES))


class CandidateStorage(Protocol):
    async def put_candidate(
        self, ctx: TenantContext, run_id: str, candidate_id: str, data: bytes, mime: str
    ) -> str: ...

    async def read(self, ctx: TenantContext, ref: str) -> bytes: ...

    async def read_link(self, ctx: TenantContext, ref: str) -> tuple[str, str]:
        """(url, expiresAt) for one candidate blob, 15 minutes."""

    async def read_generation(self, ctx: TenantContext, working_ref: dict[str, str]) -> bytes:
        """Bytes of a 005 generation working copy (`{container, blob}`) of the tenant."""

    async def set_pinned(self, ctx: TenantContext, ref: str, pinned: bool) -> None:
        """Mark a candidate blob as referenced by a pinned replay (lifecycle keeps it)."""


class AzureCandidateStorage:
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

    async def _download(self, loc: BlobLocation) -> bytes:
        from azure.core.exceptions import ResourceNotFoundError

        blob = self._client().get_blob_client(loc.container, loc.blob_name)
        try:
            stream = await blob.download_blob()
            return await stream.readall()
        except ResourceNotFoundError as exc:
            raise JrError("NOT_FOUND") from exc

    async def put_candidate(
        self, ctx: TenantContext, run_id: str, candidate_id: str, data: bytes, mime: str
    ) -> str:
        from azure.storage.blob import ContentSettings

        relative = candidate_relative(run_id, candidate_id, mime)
        loc = resolve(ctx, CONTAINER, relative)
        blob = self._client().get_blob_client(loc.container, loc.blob_name)
        await blob.upload_blob(
            data,
            overwrite=True,
            content_settings=ContentSettings(content_type=mime),
            metadata={"aigenerated": "true", "source": "jagarupa-campaign"},
        )
        return relative

    async def read(self, ctx: TenantContext, ref: str) -> bytes:
        return await self._download(location(ctx, ref))

    async def read_generation(self, ctx: TenantContext, working_ref: dict[str, str]) -> bytes:
        loc = BlobLocation(working_ref["container"], working_ref["blob"])
        assert_owned(ctx, loc)
        if loc.container != GENERATIONS_CONTAINER:
            raise JrError("NOT_FOUND")
        return await self._download(loc)

    async def read_link(self, ctx: TenantContext, ref: str) -> tuple[str, str]:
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
        return f"{base}/{loc.container}/{quote(loc.blob_name)}?{sas}", link_expiry()

    async def set_pinned(self, ctx: TenantContext, ref: str, pinned: bool) -> None:
        from azure.core.exceptions import ResourceNotFoundError

        loc = location(ctx, ref)
        blob = self._client().get_blob_client(loc.container, loc.blob_name)
        try:
            props = await blob.get_blob_properties()
            metadata = dict(props.metadata or {})
            if pinned:
                metadata["pinned"] = "true"
            else:
                metadata.pop("pinned", None)
            await blob.set_blob_metadata(metadata)
        except ResourceNotFoundError:
            return

    async def close(self) -> None:
        if self._service is not None:
            await self._service.close()
        if self._credential is not None:
            from app.core.azure_auth import close_credential

            await close_credential(self._credential)
