"""Tenant-scoped Blob paths and per-blob read SAS (FR-020, research R6).

Every blob of a tenant lives at `<container>/<tenantId>/<relative>`. SAS tokens are user delegation
SAS for one blob, read only, at most 15 minutes, issued only after the tenant prefix check. With
JR_AUTH_MODE=keys (dev-only exception, constitution XI) the same per-blob read SAS is signed with
the account key instead (`SharedKeySigner`); scope, permission and lifetime are unchanged.
"""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass
from datetime import timedelta
from typing import TYPE_CHECKING, Protocol

from app.core.errors import JrError
from app.core.ids import utcnow

if TYPE_CHECKING:
    from azure.storage.blob import UserDelegationKey

    from app.tenancy.context import TenantContext

# Storage containers from docs/deployment/00-conventions.md.
BLOB_CONTAINERS = frozenset(
    {"originals", "library", "assets", "brandkits", "playbooks", "raw-generations", "cutouts"}
)
SAS_MAX_MINUTES = 15
_SAFE = re.compile(r"^[A-Za-z0-9._\-/ ]+$")


@dataclass(frozen=True)
class BlobLocation:
    container: str
    blob_name: str


def resolve(ctx: TenantContext, purpose: str, relative: str) -> BlobLocation:
    if purpose not in BLOB_CONTAINERS:
        raise JrError("VALIDATION_ERROR", details={"fields": {"purpose": "unknown container"}})
    rel = (relative or "").replace("\\", "/")
    if not rel or rel.startswith("/") or not _SAFE.match(rel):
        raise JrError("VALIDATION_ERROR", details={"fields": {"path": "invalid path"}})
    parts = rel.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise JrError("VALIDATION_ERROR", details={"fields": {"path": "invalid path"}})
    return BlobLocation(purpose, posixpath.join(ctx.tenant_id, rel))


def assert_owned(ctx: TenantContext, location: BlobLocation) -> None:
    if location.container not in BLOB_CONTAINERS:
        raise JrError("NOT_FOUND")
    name = location.blob_name
    if not name.startswith(f"{ctx.tenant_id}/") or ".." in name.split("/"):
        raise JrError("NOT_FOUND")


class DelegationKeyProvider(Protocol):
    async def get_user_delegation_key(self, key_start_time, key_expiry_time) -> UserDelegationKey:
        """Matches `azure.storage.blob.aio.BlobServiceClient.get_user_delegation_key`."""


class SharedKeySigner:
    """Signs per-blob SAS with the storage account key (JR_AUTH_MODE=keys only)."""

    def __init__(self, account_key: str) -> None:
        self._account_key = account_key

    @property
    def account_key(self) -> str:
        return self._account_key

    def __repr__(self) -> str:
        return "SharedKeySigner(***)"


async def issue_read_sas(
    ctx: TenantContext,
    location: BlobLocation,
    *,
    account_name: str,
    key_provider: DelegationKeyProvider | SharedKeySigner,
    minutes: int = SAS_MAX_MINUTES,
) -> str:
    """Return a read-only SAS URL query string for one blob of the active tenant."""
    assert_owned(ctx, location)
    from azure.storage.blob import BlobSasPermissions, generate_blob_sas

    minutes = max(1, min(minutes, SAS_MAX_MINUTES))
    start = utcnow() - timedelta(minutes=1)
    expiry = utcnow() + timedelta(minutes=minutes)
    signing: dict[str, object]
    if isinstance(key_provider, SharedKeySigner):
        signing = {"account_key": key_provider.account_key}
    else:
        signing = {"user_delegation_key": await key_provider.get_user_delegation_key(start, expiry)}
    return generate_blob_sas(
        account_name=account_name,
        container_name=location.container,
        blob_name=location.blob_name,
        permission=BlobSasPermissions(read=True),
        start=start,
        expiry=expiry,
        **signing,
    )
