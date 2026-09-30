"""Chain verification (T017, research R11): recompute hashes and links of a tenant chain.

Full mode starts at genesis (seq 1) or, after a purge, at the entry following the latest
`chain.checkpoint` range with `lastRemovedHash` as the expected link. Incremental mode starts at
the head's last verified position (re-checking that entry). The first break is reported with its
kind: `content_changed`, `link_broken`, `sequence_gap` or `duplicate`.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import TYPE_CHECKING, Any, Literal

from app.audit.canonical import GENESIS_PREV_HASH, entry_hash
from app.audit.repository import SCAN_PAGE
from app.audit.retention import full_max_age_hours
from app.core.ids import iso, utcnow

if TYPE_CHECKING:
    from app.audit.service import AuditService
    from app.tenancy.context import TenantContext

Mode = Literal["full", "incremental"]
BreakKind = Literal["content_changed", "link_broken", "sequence_gap", "duplicate"]


@dataclass
class _Start:
    seq: int
    prev: str
    kind: str
    recheck: dict[str, Any] | None = None


def _parse(value: str | None) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


class ChainVerifier:
    def __init__(self, audit: AuditService) -> None:
        self.audit = audit
        self.repo = audit.repo

    async def _full_start(self, ctx: TenantContext) -> _Start:
        checkpoint = await self.repo.latest_checkpoint(ctx)
        if checkpoint is not None:
            after = checkpoint.get("after") or {}
            to_seq = int(after.get("toSeq") or 0)
            if to_seq > 0:
                return _Start(to_seq + 1, str(after.get("lastRemovedHash")), "checkpoint")
        return _Start(1, GENESIS_PREV_HASH, "genesis")

    def full_is_recent(self, head: dict[str, Any]) -> bool:
        """True when the last full verification is younger than `fullMaxAgeHours` and intact."""
        at = _parse(head.get("fullVerifiedAt"))
        return (
            at is not None
            and head.get("lastBreak") is None
            and utcnow() - at < timedelta(hours=full_max_age_hours())
        )

    async def verify(self, ctx: TenantContext, mode: Mode = "incremental") -> dict[str, Any]:
        await self.audit.ensure_genesis(ctx)
        async with self.audit.lock(ctx.tenant_id):
            found = await self.audit.head(ctx)
            assert found is not None
            head = found[0]
            used: Mode = mode
            start: _Start
            verified_seq = int(head.get("verifiedSeq") or 0)
            if mode == "incremental" and verified_seq > 0 and head.get("lastBreak") is None:
                start = _Start(verified_seq, str(head.get("verifiedHash")), "checkpoint")
                start.recheck = {"seq": verified_seq, "hash": head.get("verifiedHash")}
            else:
                used = "full"
                start = await self._full_start(ctx)
            result = await self._scan(ctx, start, int(head.get("seq") or 0))
        now = iso()
        out: dict[str, Any] = {
            "status": "broken" if result["breakKind"] else "intact",
            "mode": used,
            "verifiedAt": now,
            "headSeq": int(head.get("seq") or 0),
            "headHash": str(head.get("hash") or GENESIS_PREV_HASH),
            "entriesChecked": result["checked"],
            "startSeq": max(1, start.seq),
            "startKind": "checkpoint" if start.kind == "checkpoint" else "genesis",
            "firstBreakSeq": result["breakSeq"],
            "breakKind": result["breakKind"],
        }
        fields: dict[str, Any]
        if out["status"] == "intact":
            fields = {
                "verifiedSeq": result["lastSeq"] or verified_seq,
                "verifiedHash": result["lastHash"] or head.get("verifiedHash"),
                "verifiedAt": now,
                "verifiedMode": used,
                "lastBreak": None,
            }
            if used == "full":
                fields["fullVerifiedAt"] = now
        else:
            fields = {"lastBreak": {"seq": result["breakSeq"], "kind": result["breakKind"]}}
        await self.audit.set_head_fields(ctx, fields)
        return out

    async def _scan(self, ctx: TenantContext, start: _Start, head_seq: int) -> dict[str, Any]:
        checked = 0
        expected_seq = start.seq
        prev = start.prev
        last_seq = 0
        last_hash: str | None = None

        def broken(seq: int, kind: BreakKind) -> dict[str, Any]:
            return {
                "checked": checked,
                "breakSeq": seq,
                "breakKind": kind,
                "lastSeq": last_seq,
                "lastHash": last_hash,
            }

        cursor = start.seq
        while cursor <= head_seq:
            page = await self.repo.by_seq(ctx, cursor, min(head_seq, cursor + SCAN_PAGE - 1))
            if not page:
                return broken(expected_seq, "sequence_gap")
            for entry in page:
                seq = int(entry.get("seq") or 0)
                checked += 1
                if seq < expected_seq:
                    return broken(seq, "duplicate")
                if seq > expected_seq:
                    return broken(expected_seq, "sequence_gap")
                if entry_hash(entry) != entry.get("hash"):
                    return broken(seq, "content_changed")
                if start.recheck is not None and seq == start.recheck["seq"]:
                    if entry.get("hash") != start.recheck["hash"]:
                        return broken(seq, "content_changed")
                elif entry.get("prevHash") != prev:
                    return broken(seq, "link_broken")
                prev = str(entry["hash"])
                last_seq, last_hash = seq, prev
                expected_seq = seq + 1
            cursor = int(page[-1]["seq"]) + 1
        if expected_seq <= head_seq:
            return broken(expected_seq, "sequence_gap")
        return {
            "checked": checked,
            "breakSeq": None,
            "breakKind": None,
            "lastSeq": last_seq,
            "lastHash": last_hash,
        }
