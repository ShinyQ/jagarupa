"""Data access for per-turn chat usage/telemetry (``chat_usage`` container).

Each document is one completed chat turn: model, token counts, latency, status,
and truncated input/output text. Partitioned by ``/userId``. Powers the logs and
analytics domains, and the distinct-user list for the users domain.

All blocking Cosmos calls run in a worker thread via ``asyncio.to_thread``.
"""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.db.cosmos import CosmosGateway, get_cosmos


class UsageRepository:
    """Read/write per-turn chat usage records."""

    def __init__(self, gateway: CosmosGateway, settings: Settings) -> None:
        self._container = gateway.container(settings.cosmos_usage_container)

    async def record(self, doc: dict[str, Any]) -> None:
        await asyncio.to_thread(self._container.upsert_item, doc)

    async def _query(self, query: str, params: list[dict[str, Any]]) -> list[dict[str, Any]]:
        # These are analytics-style aggregates across all users, so they span
        # partitions — cross-partition must be explicitly enabled.
        def _run() -> list[dict[str, Any]]:
            return list(
                self._container.query_items(
                    query=query,
                    parameters=params,
                    enable_cross_partition_query=True,
                )
            )

        return await asyncio.to_thread(_run)

    async def _scalar(self, query: str, params: list[dict[str, Any]]) -> Any:
        rows = await self._query(query, params)
        return rows[0] if rows else None

    @staticmethod
    def _log_filters(status: str | None, search: str | None) -> tuple[str, list[dict[str, Any]]]:
        clauses: list[str] = []
        params: list[dict[str, Any]] = []
        if status:
            clauses.append("c.status = @status")
            params.append({"name": "@status", "value": status})
        if search:
            clauses.append("(CONTAINS(c.input, @q, true) OR CONTAINS(c.output, @q, true))")
            params.append({"name": "@q", "value": search})
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        return where, params

    async def list_logs(
        self,
        *,
        status: str | None = None,
        search: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> list[dict[str, Any]]:
        where, params = self._log_filters(status, search)
        query = f"SELECT * FROM c{where} ORDER BY c.timestamp DESC OFFSET @offset LIMIT @limit"
        params = [
            *params,
            {"name": "@offset", "value": int(offset)},
            {"name": "@limit", "value": int(limit)},
        ]
        return await self._query(query, params)

    async def count_logs(self, *, status: str | None = None, search: str | None = None) -> int:
        where, params = self._log_filters(status, search)
        value = await self._scalar(f"SELECT VALUE COUNT(1) FROM c{where}", params)
        return int(value or 0)

    async def usage_since(self, cutoff_iso: str) -> list[dict[str, Any]]:
        return await self._query(
            "SELECT * FROM c WHERE c.timestamp >= @cutoff",
            [{"name": "@cutoff", "value": cutoff_iso}],
        )

    async def user_activity(self) -> list[dict[str, Any]]:
        """One row per user: {userId, email, calls, lastActive, joined}.

        Aggregated in Python: cross-partition ``GROUP BY`` with projected columns
        isn't supported by all Cosmos accounts (only ``SELECT VALUE <agg>`` is),
        so we project the raw rows and fold them here. Fine at template scale.
        """
        rows = await self._query(
            "SELECT c.userId AS userId, c.userEmail AS email, c.timestamp AS ts FROM c",
            [],
        )
        agg: dict[str, dict[str, Any]] = {}
        for r in rows:
            uid = r.get("userId") or ""
            if not uid:
                continue
            bucket = agg.setdefault(
                uid,
                {"userId": uid, "email": "", "calls": 0, "lastActive": "", "joined": ""},
            )
            bucket["calls"] += 1
            if r.get("email"):
                bucket["email"] = r["email"]
            ts = r.get("ts") or ""
            if ts:
                # ISO-8601 strings sort lexicographically.
                if not bucket["lastActive"] or ts > bucket["lastActive"]:
                    bucket["lastActive"] = ts
                if not bucket["joined"] or ts < bucket["joined"]:
                    bucket["joined"] = ts
        return list(agg.values())


def get_usage_repository(
    gateway: CosmosGateway = Depends(get_cosmos),
) -> UsageRepository:
    """FastAPI dependency factory."""
    return UsageRepository(gateway, get_settings())


def try_build_usage_repository() -> UsageRepository | None:
    """Best-effort constructor for non-request code (chat streaming).

    Returns ``None`` when Cosmos is not configured, so usage recording silently
    no-ops instead of failing the chat request.
    """
    from app.db.cosmos import get_cosmos_gateway

    try:
        return UsageRepository(get_cosmos_gateway(), get_settings())
    except Exception:
        return None
