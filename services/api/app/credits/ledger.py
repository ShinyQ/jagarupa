"""Per-tenant credit ledger: grant, reserve, settle, refund, adjust (FR-048 to FR-050, R10).

The balance doc `{available, reserved}` is updated with ETag `If-Match` (retried on 412) and a
per-tenant in-process lock (single api replica), then an append-only entry is written. Invariant:
available == sum(grant) + sum(adjust) - sum(settle) - open reservations, and available >= 0.
"""

from __future__ import annotations

import asyncio
import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from app.core.errors import JrError
from app.core.ids import iso, ulid
from app.core.telemetry import span
from app.credits.repository import LedgerRepository
from app.db.errors import Conflict, PreconditionFailed

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

MAX_ETAG_RETRIES = 5


@dataclass(frozen=True)
class Settlement:
    reserved: int
    actual: int
    refunded: int

    def as_payload(self) -> dict[str, int]:
        return {"reserved": self.reserved, "actual": self.actual, "refunded": self.refunded}


class CreditLedger:
    def __init__(self, repo: LedgerRepository) -> None:
        self._repo = repo
        self._locks: dict[str, asyncio.Lock] = {}

    def _lock(self, tenant_id: str) -> asyncio.Lock:
        return self._locks.setdefault(tenant_id, asyncio.Lock())

    async def _mutate(
        self, ctx: TenantContext, change: Callable[[dict[str, Any]], dict[str, Any]]
    ) -> dict[str, Any]:
        async with self._lock(ctx.tenant_id):
            return await self._mutate_locked(ctx, change)

    async def _mutate_locked(
        self, ctx: TenantContext, change: Callable[[dict[str, Any]], dict[str, Any]]
    ) -> dict[str, Any]:
        for attempt in range(MAX_ETAG_RETRIES):
            current = await self._repo.get_balance(ctx)
            if current is None:
                fresh = {"type": "credit_balance", "available": 0, "reserved": 0}
                try:
                    await self._repo.create_balance(ctx, {**fresh, "updatedAt": iso()})
                except Conflict:
                    pass
                continue
            etag = current.get("_etag", "")
            updated = change(dict(current))
            updated["updatedAt"] = iso()
            try:
                await self._repo.replace_balance(ctx, updated, etag)
                return updated
            except PreconditionFailed:
                await asyncio.sleep(random.uniform(0.005, 0.05) * (attempt + 1))
        raise JrError("INTERNAL_ERROR", "Credit balance is busy; retry.")

    async def _entry(
        self,
        ctx: TenantContext,
        entry_type: str,
        amount: int,
        run_id: str | None,
        reason: str,
    ) -> str:
        entry_id = f"ce-{ulid()}"
        await self._repo.add_entry(
            ctx,
            {
                "id": entry_id,
                "type": "credit_entry",
                "entryType": entry_type,
                "amount": amount,
                "runId": run_id,
                "reason": reason,
                "actor": ctx.user_id,
                "createdAt": iso(),
            },
        )
        return entry_id

    async def grant(self, ctx: TenantContext, amount: int, reason: str) -> str:
        if amount <= 0:
            raise ValueError("grant amount must be positive")

        def change(doc: dict[str, Any]) -> dict[str, Any]:
            doc["available"] = int(doc.get("available", 0)) + amount
            return doc

        await self._mutate(ctx, change)
        return await self._entry(ctx, "grant", amount, None, reason)

    async def reserve(self, ctx: TenantContext, run_id: str, amount: int) -> str:
        with span("jr.credits.reserve", tenant=ctx.tenant_id, run=run_id, credits=amount):

            def change(doc: dict[str, Any]) -> dict[str, Any]:
                available = int(doc.get("available", 0))
                if available < amount:
                    raise JrError(
                        "INSUFFICIENT_CREDITS",
                        details={"available": available, "required": amount},
                    )
                doc["available"] = available - amount
                doc["reserved"] = int(doc.get("reserved", 0)) + amount
                return doc

            await self._mutate(ctx, change)
            return await self._entry(ctx, "reserve", amount, run_id, "run_admission")

    async def _closed(self, ctx: TenantContext, run_id: str, reserved: int) -> Settlement | None:
        """The settlement already recorded for this run, if any (settle and refund are
        idempotent per run so retries and races never release a reservation twice)."""
        for entry in await self._repo.list_entries(ctx, limit=20, run_id=run_id):
            if entry["entryType"] == "settle":
                return Settlement(reserved, entry["amount"], max(0, reserved - entry["amount"]))
            if entry["entryType"] == "refund":
                return Settlement(reserved, 0, entry["amount"])
        return None

    async def settle(
        self, ctx: TenantContext, run_id: str, reserved: int, actual: int, reason: str = "run_end"
    ) -> Settlement:
        """Settle to `actual` (clamped to the reservation); a zero actual is a full refund."""
        actual = max(0, min(actual, reserved))
        if actual == 0:
            return await self.refund(ctx, run_id, reserved, reason)
        with span("jr.credits.settle", tenant=ctx.tenant_id, run=run_id, credits=actual):
            async with self._lock(ctx.tenant_id):
                done = await self._closed(ctx, run_id, reserved)
                if done is not None:
                    return done

                def change(doc: dict[str, Any]) -> dict[str, Any]:
                    doc["reserved"] = max(0, int(doc.get("reserved", 0)) - reserved)
                    doc["available"] = int(doc.get("available", 0)) + (reserved - actual)
                    return doc

                await self._mutate_locked(ctx, change)
                await self._entry(ctx, "settle", actual, run_id, reason)
                return Settlement(reserved, actual, reserved - actual)

    async def refund(
        self, ctx: TenantContext, run_id: str, reserved: int, reason: str
    ) -> Settlement:
        with span("jr.credits.refund", tenant=ctx.tenant_id, run=run_id, credits=reserved):
            async with self._lock(ctx.tenant_id):
                done = await self._closed(ctx, run_id, reserved)
                if done is not None:
                    return done

                def change(doc: dict[str, Any]) -> dict[str, Any]:
                    doc["reserved"] = max(0, int(doc.get("reserved", 0)) - reserved)
                    doc["available"] = int(doc.get("available", 0)) + reserved
                    return doc

                await self._mutate_locked(ctx, change)
                await self._entry(ctx, "refund", reserved, run_id, reason)
                return Settlement(reserved, 0, reserved)

    async def run_entries(self, ctx: TenantContext, run_id: str) -> list[dict[str, Any]]:
        """Ledger entries of one run of the context tenant (014 plan totals, FR-031)."""
        return await self._repo.list_entries(ctx, limit=20, run_id=run_id)

    async def has_grant(self, ctx: TenantContext, reason: str) -> bool:
        entries = await self._repo.list_entries(ctx, limit=50)
        return any(e["entryType"] == "grant" and e.get("reason") == reason for e in entries)

    async def summary(self, ctx: TenantContext, limit: int = 20) -> dict[str, Any]:
        balance = await self._repo.get_balance(ctx) or {}
        entries = await self._repo.list_entries(ctx, limit=limit)
        return {
            "available": int(balance.get("available", 0)),
            "reserved": int(balance.get("reserved", 0)),
            "recent": [
                {
                    "entryType": e["entryType"],
                    "amount": e["amount"],
                    "runId": e.get("runId"),
                    "reason": e.get("reason", ""),
                    "createdAt": e["createdAt"],
                }
                for e in entries
            ],
        }
