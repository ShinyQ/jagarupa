"""Blob storage for generations (FR-050, FR-053, research R10).

Container `raw-generations`, names from `tenancy.blob_paths.resolve`:
`<tenantId>/runs/<runId>/<genId>.<ext>` (raw, unmodified, C2PA kept), `<genId>.fit.png` (working
copy) and `partials/<genId>-<n>.png` (deleted when the operation ends). Reads and links check the
tenant prefix first; links are per-blob read-only user delegation SAS, at most 15 minutes.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, Protocol
from urllib.parse import quote

from app.core.config import Settings
from app.core.errors import JrError
from app.tenancy.blob_paths import BlobLocation, assert_owned, issue_read_sas, resolve

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

CONTAINER = "raw-generations"


def raw_relative(run_id: str, gen_id: str, ext: str) -> str:
    return f"runs/{run_id}/{gen_id}.{ext}"


def fit_relative(run_id: str, gen_id: str) -> str:
    return f"runs/{run_id}/{gen_id}.fit.png"


def partial_relative(run_id: str, gen_id: str, index: int) -> str:
    return f"runs/{run_id}/partials/{gen_id}-{index}.png"


def event_ref(ctx: TenantContext, ref: dict[str, str]) -> str:
    """Path relative to the tenant storage root (`raw-generations/runs/...`) for events and
    provenance; never carries the tenant id or a URL."""
    prefix = f"{ctx.tenant_id}/"
    blob = ref["blob"]
    return f"{ref['container']}/{blob[len(prefix) :] if blob.startswith(prefix) else blob}"


class ImageBlobStore(Protocol):
    async def put(
        self, ctx: TenantContext, relative: str, data: bytes, mime: str
    ) -> dict[str, str]: ...

    async def delete(self, ctx: TenantContext, ref: dict[str, str]) -> None: ...

    async def read_link(
        self, ctx: TenantContext, ref: dict[str, str], minutes: int = 15
    ) -> str: ...


class AzureImageBlobStore:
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

    async def put(
        self, ctx: TenantContext, relative: str, data: bytes, mime: str
    ) -> dict[str, str]:
        from azure.storage.blob import ContentSettings

        loc = resolve(ctx, CONTAINER, relative)
        blob = self._client().get_blob_client(loc.container, loc.blob_name)
        await blob.upload_blob(
            data, overwrite=True, content_settings=ContentSettings(content_type=mime)
        )
        return {"container": loc.container, "blob": loc.blob_name}

    async def delete(self, ctx: TenantContext, ref: dict[str, str]) -> None:
        from azure.core.exceptions import ResourceNotFoundError

        loc = BlobLocation(ref["container"], ref["blob"])
        assert_owned(ctx, loc)
        try:
            await self._client().get_blob_client(loc.container, loc.blob_name).delete_blob()
        except ResourceNotFoundError:
            return

    async def read_link(self, ctx: TenantContext, ref: dict[str, str], minutes: int = 15) -> str:
        from app.library.storage import account_name_from, sas_key_provider

        loc = BlobLocation(ref["container"], ref["blob"])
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
