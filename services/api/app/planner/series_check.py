"""SeriesCheckService (feature 014, research R13, FR-034 to FR-036, T054).

Advisory, code-only consistency check over the finished items of a plan: the chosen base image of
each item's latest attempt (tenant-scoped candidate storage), 007 fingerprints when registered
(local pHash otherwise), metrics from `series_metrics`. Cached on the plan by input hash; never
changes a verdict or an approval (constitution V).
"""

from __future__ import annotations

import hashlib
import logging
from typing import TYPE_CHECKING, Any

from app.campaign import preferences
from app.core.ids import iso
from app.core.telemetry import span
from app.planner import ports, series_metrics

if TYPE_CHECKING:
    from app.planner.core import PlannerCore
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

INCLUDED_STATES = frozenset({"ready", "approved", "changes_requested"})


class SeriesCheckService:
    def __init__(self, core: PlannerCore) -> None:
        self.core = core
        # (tenant, plan) -> (input hash, result); the plan only stores the status so a read does
        # not change the plan etag unless the status changed.
        self._cache: dict[tuple[str, str], tuple[str, dict[str, Any]]] = {}

    async def _chosen(self, ctx: TenantContext, run_id: str) -> dict[str, Any] | None:
        deps = self.core.campaign
        if deps is None:
            return None
        results = await deps.repo.list_run_docs(ctx, run_id, "campaign_result")
        candidate_id = (results[0].get("candidateId") if results else None) or None
        docs = await deps.repo.list_run_docs(ctx, run_id, "campaign_candidate")
        if candidate_id:
            docs = [d for d in docs if d["id"] == candidate_id] or docs
        ready = [d for d in docs if d.get("workingRef")]
        if not ready:
            return None
        return ready[0] if candidate_id else sorted(ready, key=lambda d: d.get("loop", 0))[-1]

    async def check(self, ctx: TenantContext, plan_id: str) -> dict[str, Any]:
        doc, _ = await self.core.load(ctx, plan_id)
        items = [
            i
            for i in doc.get("items", [])
            if i.get("state") in INCLUDED_STATES and i.get("latestRunId")
        ]
        key = hashlib.sha256(
            "|".join(sorted(f"{i['itemId']}:{i['latestRunId']}" for i in items)).encode()
        ).hexdigest()[:32]
        cached = self._cache.get((ctx.tenant_id, plan_id))
        if cached is not None and cached[0] == key:
            return cached[1]
        with span("jr.planner.series_check", tenant=ctx.tenant_id, plan=plan_id) as current:
            stats = []
            for item in items:
                candidate = await self._chosen(ctx, item["latestRunId"])
                if candidate is None:
                    continue
                try:
                    data = await self.core.campaign.storage.read(ctx, candidate["workingRef"])  # type: ignore[union-attr]
                except Exception:  # noqa: BLE001 - a missing image only drops the item
                    logger.warning("series check could not read a candidate image")
                    continue
                embedding, phash = await ports.get("fingerprints").get(
                    ctx, item["latestRunId"], candidate["id"]
                )
                stats.append(
                    series_metrics.image_stats(
                        item["itemId"],
                        data,
                        preferences.preset_of(candidate),
                        embedding=embedding,
                        phash_hex=phash,
                    )
                )
            result = series_metrics.series_check(
                stats,
                doc["seriesLook"]["presetId"],
                self.core.config.series_check_raw,
                iso(),
            )
            current.set_attribute("jagarupa.items", len(stats))
            current.set_attribute("jagarupa.outcome", result["status"])

        self._cache[(ctx.tenant_id, plan_id)] = (key, result)
        stored = doc.get("seriesCheck") or {}
        if stored.get("inputHash") != key or doc.get("seriesCheckStale"):

            def store(fresh: dict[str, Any]) -> bool:
                fresh["seriesCheck"] = {"inputHash": key, "status": result["status"]}
                fresh.pop("seriesCheckStale", None)
                return True

            await self.core.mutate(ctx, plan_id, store)
        return result
