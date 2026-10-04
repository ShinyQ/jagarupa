"""Guardian documents (T017, data-model sections 1 and 5).

`guardian_verdict` documents live in `jr/runs` next to the run (HPK `/tenantId,/id`), one per
subject, stage and attempt with id `gv-<runId>-<subjectId>-<stage>-<attempt>`; creating an
existing id returns the stored document (idempotent on restart, FR-050). `output_fingerprints`
(one per brand, ring of 30) lives in `jr/brands` and is updated with the etag. Every read is keyed
by the context tenant and re-checked, so another tenant's document is simply not found.
"""

from __future__ import annotations

import base64
from typing import TYPE_CHECKING, Any, Protocol

import numpy as np

from app.db.cosmos import clean, hpk
from app.db.errors import Conflict, PreconditionFailed

if TYPE_CHECKING:
    from azure.cosmos.aio import ContainerProxy

    from app.tenancy.context import TenantContext

VERDICT_TYPE = "guardian_verdict"
FINGERPRINT_TYPE = "output_fingerprints"
RING_SIZE = 30
ETAG_RETRIES = 3


def verdict_id(run_id: str, subject_id: str, stage: str, attempt: int) -> str:
    return f"gv-{run_id}-{subject_id}-{stage}-{attempt}"


def latest_final_verdict(
    verdicts: list[dict[str, Any]], asset: dict[str, Any]
) -> dict[str, Any] | None:
    """The composed asset's `finalVerdictRef` verdict, else its latest final-stage verdict by
    attempt (the 009 composed asset does not always carry the ref)."""
    ref = asset.get("finalVerdictRef")
    if ref:
        found = next((v for v in verdicts if v.get("id") == ref), None)
        if found is not None:
            return found
    subject = asset.get("id") or asset.get("composedAssetId")
    mine = [v for v in verdicts if v.get("stage") == "final" and v.get("subjectId") == subject]
    if not mine:
        return None
    return max(mine, key=lambda v: (int(v.get("attempt") or 1), str(v.get("createdAt") or "")))


def fingerprint_id(brand_id: str) -> str:
    return f"ofp-{brand_id}"


def encode_embedding(vector: np.ndarray | None) -> str | None:
    if vector is None:
        return None
    return base64.b64encode(np.asarray(vector, dtype=np.float16).tobytes()).decode("ascii")


def decode_embedding(value: str | None) -> np.ndarray | None:
    if not value:
        return None
    raw = base64.b64decode(value)
    return np.frombuffer(raw, dtype=np.float16).astype(np.float32)


def own(ctx: TenantContext, doc: dict[str, Any]) -> dict[str, Any]:
    tenant = doc.get("tenantId")
    if tenant is not None and tenant != ctx.tenant_id:
        raise ValueError("document tenant does not match context")
    return {**doc, "tenantId": ctx.tenant_id}


class GuardianRepository(Protocol):
    async def create_verdict(self, ctx: TenantContext, doc: dict[str, Any]) -> dict[str, Any]:
        """Create or return the stored document with the same id."""

    async def get_verdict(self, ctx: TenantContext, doc_id: str) -> dict[str, Any] | None: ...

    async def list_run_verdicts(self, ctx: TenantContext, run_id: str) -> list[dict[str, Any]]: ...

    async def get_fingerprints(
        self, ctx: TenantContext, brand_id: str
    ) -> tuple[dict[str, Any] | None, str | None]: ...

    async def put_fingerprints(
        self, ctx: TenantContext, doc: dict[str, Any], if_match: str | None
    ) -> str:
        """Create (if_match None) or replace; Conflict on a create race, PreconditionFailed when
        the etag changed."""


async def append_fingerprint(
    repo: GuardianRepository, ctx: TenantContext, brand_id: str, entry: dict[str, Any]
) -> None:
    """Newest first, at most 30, one entry per run (etag retry)."""
    for _ in range(ETAG_RETRIES):
        doc, etag = await repo.get_fingerprints(ctx, brand_id)
        entries = [e for e in (doc or {}).get("entries") or [] if e.get("runId") != entry["runId"]]
        body = {
            "id": fingerprint_id(brand_id),
            "type": FINGERPRINT_TYPE,
            "brandId": brand_id,
            "entries": [entry, *entries][:RING_SIZE],
        }
        try:
            await repo.put_fingerprints(ctx, body, etag)
            return
        except (Conflict, PreconditionFailed):
            continue


class CosmosGuardianRepository:
    def __init__(self, runs: ContainerProxy, brands: ContainerProxy) -> None:
        self._runs = runs
        self._brands = brands

    async def create_verdict(self, ctx: TenantContext, doc: dict[str, Any]) -> dict[str, Any]:
        from azure.cosmos.exceptions import CosmosResourceExistsError

        body = own(ctx, {**doc, "type": VERDICT_TYPE})
        try:
            await self._runs.create_item(body)
        except CosmosResourceExistsError:
            existing = await self.get_verdict(ctx, body["id"])
            if existing is not None:
                return existing
            raise
        return body

    async def get_verdict(self, ctx: TenantContext, doc_id: str) -> dict[str, Any] | None:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        try:
            doc = await self._runs.read_item(doc_id, partition_key=hpk(ctx.tenant_id, doc_id))
        except CosmosResourceNotFoundError:
            return None
        body = clean(doc)
        body.pop("_etag", None)
        if body.get("tenantId") != ctx.tenant_id or body.get("type") != VERDICT_TYPE:
            return None
        return body

    async def list_run_verdicts(self, ctx: TenantContext, run_id: str) -> list[dict[str, Any]]:
        items = self._runs.query_items(
            "SELECT * FROM c WHERE c.tenantId = @t AND c.type = @k AND c.runId = @r",
            parameters=[
                {"name": "@t", "value": ctx.tenant_id},
                {"name": "@k", "value": VERDICT_TYPE},
                {"name": "@r", "value": run_id},
            ],
            partition_key=[ctx.tenant_id],
        )
        out = []
        async for doc in items:
            body = clean(doc)
            body.pop("_etag", None)
            if body.get("tenantId") == ctx.tenant_id:
                out.append(body)
        return out

    async def get_fingerprints(
        self, ctx: TenantContext, brand_id: str
    ) -> tuple[dict[str, Any] | None, str | None]:
        from azure.cosmos.exceptions import CosmosResourceNotFoundError

        item_id = fingerprint_id(brand_id)
        try:
            doc = await self._brands.read_item(item_id, partition_key=hpk(ctx.tenant_id, item_id))
        except CosmosResourceNotFoundError:
            return None, None
        body = clean(doc)
        etag = str(body.pop("_etag", "")) or None
        if body.get("tenantId") != ctx.tenant_id or body.get("type") != FINGERPRINT_TYPE:
            return None, None
        return body, etag

    async def put_fingerprints(
        self, ctx: TenantContext, doc: dict[str, Any], if_match: str | None
    ) -> str:
        from azure.core import MatchConditions
        from azure.cosmos.exceptions import (
            CosmosAccessConditionFailedError,
            CosmosResourceExistsError,
        )

        body = own(ctx, {**doc, "type": FINGERPRINT_TYPE})
        try:
            if if_match:
                saved = await self._brands.replace_item(
                    body["id"],
                    body,
                    etag=if_match,
                    match_condition=MatchConditions.IfNotModified,
                )
            else:
                saved = await self._brands.create_item(body)
        except CosmosResourceExistsError as exc:
            raise Conflict(str(exc)) from exc
        except CosmosAccessConditionFailedError as exc:
            raise PreconditionFailed(str(exc)) from exc
        return str(saved.get("_etag", ""))
