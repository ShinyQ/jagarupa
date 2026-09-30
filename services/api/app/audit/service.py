"""Shared audit service (T013, research R8): every tenant audit entry, from every feature, is
appended to one per-tenant SHA-256 hash chain.

`append` serializes a tenant's appends with an in-process lock (the api runs one replica),
reads the chain head, assigns the next gap-free `seq`, links `prevHash`, stamps `retainUntil`,
computes the RFC 8785 hash, creates the entry and then replaces the head with its etag. A crash
between create and head replace leaves the head behind; the head is repaired from `max_seq` on
first use per tenant and on any head conflict. The first append of a tenant writes
`chain.genesis {count, digest}` over the entries written before the chain existed.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

from app.audit.canonical import GENESIS_PREV_HASH, digest, entry_hash
from app.audit.repository import AuditRepository
from app.audit.retention import retain_until
from app.core.ids import iso, ulid
from app.db.errors import Conflict, PreconditionFailed

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

CHAIN_VERSION = 1


def actor_provider(ctx: TenantContext) -> str:
    return "system" if ctx.system else ("demo" if ctx.demo else "entra")


class AuditService:
    def __init__(self, repo: AuditRepository) -> None:
        self.repo = repo
        self._locks: dict[str, asyncio.Lock] = {}
        self._heads: dict[str, tuple[dict[str, Any], str]] = {}

    def lock(self, tenant_id: str) -> asyncio.Lock:
        lock = self._locks.get(tenant_id)
        if lock is None:
            lock = self._locks[tenant_id] = asyncio.Lock()
        return lock

    # Chain head -------------------------------------------------------------------------------

    async def _repair(self, ctx: TenantContext) -> tuple[dict[str, Any], str] | None:
        """Head from storage, moved forward to the last created entry when it lags."""
        current = await self.repo.get_head(ctx)
        top = await self.repo.max_seq(ctx)
        head, etag = current if current is not None else (None, None)
        if top == 0:
            return current
        if head is not None and int(head.get("seq") or 0) >= top:
            return current
        last = (await self.repo.by_seq(ctx, top, top) or [None])[0]
        if last is None:
            return current
        repaired = {**(head or {}), "seq": top, "hash": last["hash"], "updatedAt": iso()}
        logger.warning("audit chain head repaired (seq=%s)", top)
        new_etag = await self.repo.put_head(ctx, repaired, etag)
        return repaired, new_etag

    async def head(self, ctx: TenantContext) -> tuple[dict[str, Any], str] | None:
        cached = self._heads.get(ctx.tenant_id)
        if cached is not None:
            return cached
        found = await self._repair(ctx)
        if found is not None:
            self._heads[ctx.tenant_id] = found
        return found

    async def set_head_fields(self, ctx: TenantContext, fields: dict[str, Any]) -> None:
        """Verification results on the head (`verified*`, `lastBreak`); same lock as appends."""
        async with self.lock(ctx.tenant_id):
            for _ in range(3):
                current = await self.head(ctx)
                if current is None:
                    return
                head, etag = current
                updated = {**head, **fields, "updatedAt": iso()}
                try:
                    new_etag = await self.repo.put_head(ctx, updated, etag)
                except PreconditionFailed:
                    self._heads.pop(ctx.tenant_id, None)
                    continue
                self._heads[ctx.tenant_id] = (updated, new_etag)
                return

    # Appends ----------------------------------------------------------------------------------

    def _entry(
        self,
        ctx: TenantContext,
        action: str,
        target: str,
        before: dict[str, Any] | None,
        after: dict[str, Any] | None,
        *,
        doc_type: str,
        body: dict[str, Any] | None,
        doc_id: str | None,
        provider: str | None,
        created_at: str | None,
    ) -> dict[str, Any]:
        created = created_at or iso()
        if doc_type == "audit_entry":
            entry: dict[str, Any] = {
                "id": doc_id or f"a-{ulid()}",
                "type": doc_type,
                "tenantId": ctx.tenant_id,
                "actor": ctx.user_id,
                "actorProvider": provider or actor_provider(ctx),
                "demo": ctx.demo,
                "action": action,
                "target": target,
                "before": before,
                "after": after,
                "requestId": ctx.request_id,
                "createdAt": created,
            }
        else:
            entry = {
                "id": doc_id or f"a-{ulid()}",
                "type": doc_type,
                "tenantId": ctx.tenant_id,
                "action": action,
                "createdAt": created,
            }
        if body:
            entry.update(body)
        return entry

    async def _link_and_create(
        self, ctx: TenantContext, entry: dict[str, Any], head: tuple[dict[str, Any], str] | None
    ) -> tuple[dict[str, Any], str]:
        seq = int(head[0]["seq"]) + 1 if head is not None else 1
        prev = head[0]["hash"] if head is not None else GENESIS_PREV_HASH
        entry.update(
            seq=seq,
            prevHash=prev,
            retainUntil=retain_until(entry["createdAt"]),
            chainVersion=CHAIN_VERSION,
        )
        entry["hash"] = entry_hash(entry)
        base = head[0] if head is not None else {}
        new_head = {**base, "seq": seq, "hash": entry["hash"], "updatedAt": iso()}
        try:
            await self.repo.add(ctx, entry)
            etag = await self.repo.put_head(ctx, new_head, head[1] if head is not None else None)
        except (PreconditionFailed, Conflict):
            self._heads.pop(ctx.tenant_id, None)
            repaired = await self._repair(ctx)
            if repaired is None:
                raise
            self._heads[ctx.tenant_id] = repaired
            return entry, repaired[1]
        except Exception:
            # Unknown outcome (throttling, timeout): never reuse the cached head, so the next
            # append re-reads storage instead of forking the chain.
            self._heads.pop(ctx.tenant_id, None)
            raise
        self._heads[ctx.tenant_id] = (new_head, etag)
        return entry, etag

    async def _genesis(self, ctx: TenantContext) -> tuple[dict[str, Any], str]:
        old = await self.repo.unchained(ctx)
        entry = self._entry(
            ctx,
            "chain.genesis",
            f"tenant:{ctx.tenant_id}",
            None,
            {"count": len(old), "digest": digest(old)},
            doc_type="audit_entry",
            body=None,
            doc_id=None,
            provider="system",
            created_at=None,
        )
        entry["actor"] = "system"
        await self._link_and_create(ctx, entry, None)
        return self._heads[ctx.tenant_id]

    async def ensure_genesis(self, ctx: TenantContext) -> bool:
        """Idempotent: writes `chain.genesis` when the tenant has no chain yet."""
        async with self.lock(ctx.tenant_id):
            if await self.head(ctx) is not None:
                return False
            await self._genesis(ctx)
            return True

    async def append(
        self,
        ctx: TenantContext,
        action: str,
        target: str,
        before: dict[str, Any] | None = None,
        after: dict[str, Any] | None = None,
        *,
        doc_type: str = "audit_entry",
        body: dict[str, Any] | None = None,
        doc_id: str | None = None,
        actor_provider: str | None = None,
        created_at: str | None = None,
    ) -> dict[str, Any]:
        """Append one entry to the tenant chain and return the stored document. Raises on
        failure (callers that must never fail wrap it, see `AuditWriter`)."""
        async with self.lock(ctx.tenant_id):
            head = await self.head(ctx)
            if head is not None and int(head[0].get("seq") or 0) != await self.repo.max_seq(ctx):
                # Another process (operator script) or an unknown outcome advanced the chain.
                self._heads.pop(ctx.tenant_id, None)
                head = await self.head(ctx)
            if head is None:
                head = await self._genesis(ctx)
            entry = self._entry(
                ctx,
                action,
                target,
                before,
                after,
                doc_type=doc_type,
                body=body,
                doc_id=doc_id,
                provider=actor_provider,
                created_at=created_at,
            )
            stored, _ = await self._link_and_create(ctx, entry, head)
            return stored
