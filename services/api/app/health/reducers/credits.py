"""Credits reducer (T029, FR-027): balance from `credit_balance`; consumed (settle), refunded
(refund) and granted (grant) from `credit_entry` documents in the period."""

from __future__ import annotations

from typing import Any

from app.health.models import Credits


def credits(balance: dict[str, Any] | None, entries: list[dict[str, Any]]) -> Credits:
    def total(kind: str) -> int:
        return sum(int(e.get("amount") or 0) for e in entries if e.get("entryType") == kind)

    balance = balance or {}
    return Credits(
        available=int(balance.get("available") or 0),
        reserved=max(0, int(balance.get("reserved") or 0)),
        consumed=max(0, total("settle")),
        refunded=max(0, total("refund")),
        granted=max(0, total("grant")),
    )
