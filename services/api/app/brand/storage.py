"""Blob storage for brand kit files (research R9): container `brandkits`, prefix
`<tenantId>/brandkits/<brandId>/` with `drafts/<draftId>/`, `v<n>/` and `regulated/`. Names always
come from `app.tenancy.blob_paths.resolve`; reads and links check the tenant prefix first; read
links are per-blob user delegation SAS for at most 15 minutes. No other container is written.
"""

from __future__ import annotations

from datetime import timedelta
from typing import TYPE_CHECKING, Any, Protocol
from urllib.parse import quote

from app.brand.models import BlobRef, ReadLink
from app.core.config import Settings
from app.core.errors import JrError
from app.core.ids import iso, utcnow
from app.tenancy.blob_paths import (
    SAS_MAX_MINUTES,
    BlobLocation,
    assert_owned,
    issue_read_sas,
    resolve,
)

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

CONTAINER = "brandkits"


def draft_prefix(brand_id: str, draft_id: str) -> str:
    return f"brandkits/{brand_id}/drafts/{draft_id}"


def version_prefix(brand_id: str, version: int) -> str:
    return f"brandkits/{brand_id}/v{version}"


class BrandBlobStore(Protocol):
    async def put(self, ctx: TenantContext, relative: str, data: bytes, mime: str) -> BlobRef: ...

    async def get(self, ctx: TenantContext, ref: BlobRef) -> bytes: ...

    async def copy_prefix(self, ctx: TenantContext, src: str, dst: str) -> dict[str, BlobRef]: ...

    async def delete_prefix(self, ctx: TenantContext, relative: str) -> int: ...

    async def list_prefixes(self, ctx: TenantContext, relative: str) -> dict[str, str]: ...

    async def read_link(self, ctx: TenantContext, ref: BlobRef, minutes: int = 15) -> str: ...


def links_expire_at(minutes: int = SAS_MAX_MINUTES) -> str:
    return iso(utcnow() + timedelta(minutes=minutes))


async def read_links(
    store: BrandBlobStore, ctx: TenantContext, refs: dict[str, BlobRef | None]
) -> dict[str, ReadLink]:
    expires = links_expire_at()
    out: dict[str, ReadLink] = {}
    for name, ref in refs.items():
        if ref is None:
            continue
        try:
            out[name] = ReadLink(url=await store.read_link(ctx, ref), expiresAt=expires)
        except JrError:
            continue
    return out


class AzureBrandBlobStore:
    """Keyless (DefaultAzureCredential); shares the delegation key cache pattern of 003."""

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

    async def put(self, ctx: TenantContext, relative: str, data: bytes, mime: str) -> BlobRef:
        from azure.storage.blob import ContentSettings

        loc = resolve(ctx, CONTAINER, relative)
        blob = self._client().get_blob_client(loc.container, loc.blob_name)
        await blob.upload_blob(
            data, overwrite=True, content_settings=ContentSettings(content_type=mime)
        )
        return BlobRef(container=loc.container, blob=loc.blob_name)

    async def get(self, ctx: TenantContext, ref: BlobRef) -> bytes:
        from azure.core.exceptions import ResourceNotFoundError

        loc = BlobLocation(ref.container, ref.blob)
        assert_owned(ctx, loc)
        try:
            stream = (
                await self._client().get_blob_client(loc.container, loc.blob_name).download_blob()
            )
            return await stream.readall()
        except ResourceNotFoundError as exc:
            raise JrError("NOT_FOUND") from exc

    async def copy_prefix(self, ctx: TenantContext, src: str, dst: str) -> dict[str, BlobRef]:
        """Server-side copy of every blob under `src` to `dst`; returns file name -> new ref."""
        src_loc, dst_loc = resolve(ctx, CONTAINER, src), resolve(ctx, CONTAINER, dst)
        container = self._client().get_container_client(CONTAINER)
        copied: dict[str, BlobRef] = {}
        async for item in container.list_blobs(name_starts_with=src_loc.blob_name + "/"):
            name = item.name[len(src_loc.blob_name) + 1 :]
            target = f"{dst_loc.blob_name}/{name}"
            data = await (await container.get_blob_client(item.name).download_blob()).readall()
            settings = item.content_settings
            from azure.storage.blob import ContentSettings

            await container.get_blob_client(target).upload_blob(
                data,
                overwrite=True,
                content_settings=ContentSettings(
                    content_type=settings.content_type if settings else None
                ),
            )
            copied[name] = BlobRef(container=CONTAINER, blob=target)
        return copied

    async def delete_prefix(self, ctx: TenantContext, relative: str) -> int:
        from azure.core.exceptions import ResourceNotFoundError

        loc = resolve(ctx, CONTAINER, relative)
        container = self._client().get_container_client(CONTAINER)
        deleted = 0
        async for item in container.list_blobs(name_starts_with=loc.blob_name + "/"):
            try:
                await container.delete_blob(item.name, delete_snapshots="include")
                deleted += 1
            except ResourceNotFoundError:
                continue
        return deleted

    async def list_prefixes(self, ctx: TenantContext, relative: str) -> dict[str, str]:
        """Direct child folder name -> newest last-modified ISO time (reconciler cleanup)."""
        loc = resolve(ctx, CONTAINER, relative)
        container = self._client().get_container_client(CONTAINER)
        out: dict[str, str] = {}
        async for item in container.list_blobs(name_starts_with=loc.blob_name + "/"):
            child = item.name[len(loc.blob_name) + 1 :].split("/", 1)[0]
            stamp = iso(item.last_modified) if item.last_modified else iso()
            out[child] = max(out.get(child, ""), stamp)
        return out

    async def read_link(self, ctx: TenantContext, ref: BlobRef, minutes: int = 15) -> str:
        from app.library.storage import account_name_from, sas_key_provider

        loc = BlobLocation(ref.container, ref.blob)
        assert_owned(ctx, loc)
        if loc.container != CONTAINER:
            raise JrError("NOT_FOUND")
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
