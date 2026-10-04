"""Seller-facing run summary fields (017 polish, additive to `RunView`).

`listRuns` and `getRun` add `heroThumbUrl`, `title`, `occasion`, `channels` and `verdictStatus` so
the seller UI can show real promo images and labels without one request per run. Everything is
read through the caller's `TenantContext` (point reads keyed by the context tenant, candidate refs
resolved under the tenant prefix), so another tenant's documents and blobs are never reached.

Cheap by design: only runs on the returned page are enriched, at most `CONCURRENCY` at a time, each
within `RUN_TIMEOUT_S`; product names are read once per SKU cluster. Fail soft: any error leaves the
fields of that run null and never fails the list.
"""

from __future__ import annotations

import asyncio
import logging
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from app.runs.models import Run
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

CAMPAIGN_KINDS = frozenset({"campaign", "campaign_replay"})
CONCURRENCY = 6
RUN_TIMEOUT_S = 3.0
# Library ingest: look at most this many assets of the batch for a ready thumbnail.
INGEST_ASSET_PROBE = 3
# Fallback order when the run has no stored result or pick (lower is preferred).
_STATUS_RANK = {"final": 0, "best": 1, "picked": 2, "ready": 3, "discarded": 4}
_OUTCOME_VERDICT = {"passed": "passed", "needs_review": "review", "partial": "review"}

SUMMARY_FIELDS = ("heroThumbUrl", "title", "occasion", "channels", "verdictStatus")


def verdict_status(run: Run, outcome: str | None, approved: bool = False) -> str | None:
    if run.state == "blocked":
        return "blocked"
    verdict = _OUTCOME_VERDICT.get(outcome or "")
    # A seller approval settles a "check first" result; History must not keep asking.
    return "approved" if approved and verdict is not None else verdict


def _str_or_none(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None


def _channels(value: Any) -> list[str] | None:
    if not isinstance(value, list):
        return None
    out = [c for c in value if isinstance(c, str) and c]
    return out or None


class RunSummaries:
    def __init__(self, services: Any) -> None:
        self.campaign_deps = getattr(services, "campaign_deps", None)
        self.library_deps = getattr(services, "library_deps", None)
        self.approval_repo = getattr(services, "approval_repo", None)

    async def for_runs(self, ctx: TenantContext, runs: list[Run]) -> dict[str, dict[str, Any]]:
        """Summary fields per run id; runs whose fields could not be computed are absent."""
        targets = [r for r in runs if r.tenantId == ctx.tenant_id]
        if not targets:
            return {}
        names: dict[str, asyncio.Task[str | None]] = {}
        gate = asyncio.Semaphore(CONCURRENCY)

        async def one(run: Run) -> tuple[str, dict[str, Any] | None]:
            async with gate:
                try:
                    fields = await asyncio.wait_for(self._run(ctx, run, names), RUN_TIMEOUT_S)
                except Exception as exc:  # noqa: BLE001 - fail soft, the list must not fail
                    logger.warning("run summary skipped for run %s: %s", run.id, type(exc).__name__)
                    return run.id, None
            return run.id, fields

        results = await asyncio.gather(*(one(r) for r in targets))
        return {run_id: fields for run_id, fields in results if fields}

    async def _run(
        self, ctx: TenantContext, run: Run, names: dict[str, asyncio.Task[str | None]]
    ) -> dict[str, Any]:
        if run.kind in CAMPAIGN_KINDS and self.campaign_deps is not None:
            return await self._campaign(ctx, run, names)
        if run.kind == "library_ingest" and self.library_deps is not None:
            return {"heroThumbUrl": await self._ingest_thumb(ctx, run)}
        return {}

    # Campaign runs ------------------------------------------------------------------------------

    async def _campaign(
        self, ctx: TenantContext, run: Run, names: dict[str, asyncio.Task[str | None]]
    ) -> dict[str, Any]:
        deps = self.campaign_deps
        block = run.campaign or {}
        brief: dict[str, Any] = dict(run.input or {})
        source = run.id
        result: dict[str, Any] | None = None
        if run.kind == "campaign_replay":
            from app.campaign import replay

            replay_id = brief.get("replayId")
            head = await replay.get_head(deps, ctx, replay_id) if replay_id else None
            if head is None:
                return {}
            brief = dict(head.get("brief") or {})
            source = head.get("sourceRunId") or run.id
            result = head.get("result") if isinstance(head.get("result"), dict) else None
        elif block.get("resultId"):
            result = await deps.repo.get_doc(ctx, block["resultId"], "campaign_result")
            if result is not None and result.get("runId") not in (None, run.id):
                result = None

        sku = _str_or_none(brief.get("productSkuClusterId"))
        title_task = self._product_name(ctx, sku, names) if sku else None
        outcome = (result or {}).get("outcome") or block.get("outcome")
        if run.kind == "campaign_replay" and not run.terminal:
            outcome = None
        thumb = await self._candidate_thumb(ctx, run, source, block, result)
        title = await title_task if title_task is not None else None
        if title is None:
            title = await self._snapshot_product_name(ctx, source, block)
        approved = run.kind == "campaign" and await self._approved(ctx, run.id)
        return {
            "heroThumbUrl": thumb,
            "title": title,
            "occasion": _str_or_none(brief.get("occasion")),
            "channels": _channels(brief.get("channels")),
            "verdictStatus": verdict_status(run, outcome, approved),
        }

    async def _approved(self, ctx: TenantContext, run_id: str) -> bool:
        if self.approval_repo is None:
            return False
        found = await self.approval_repo.by_run(ctx, run_id)
        return found is not None and found[0].get("state") == "approved"

    async def _snapshot_product_name(
        self, ctx: TenantContext, run_id: str, block: dict[str, Any]
    ) -> str | None:
        """Product name frozen in the run's brand snapshot: keeps the title when the SKU cluster
        was later removed or merged (for example after a library reset)."""
        snapshot_id = _str_or_none(block.get("brandSnapshotId"))
        if not snapshot_id:
            return None
        # get_doc reads inside the caller's tenant partition; the run check guards stale ids.
        snap = await self.campaign_deps.repo.get_doc(ctx, snapshot_id, "campaign_brand_snapshot")
        if not snap or snap.get("runId") not in (None, run_id):
            return None
        product = snap.get("product") if isinstance(snap.get("product"), dict) else {}
        return _str_or_none(product.get("name"))

    def _product_name(
        self, ctx: TenantContext, sku: str, names: dict[str, asyncio.Task[str | None]]
    ) -> asyncio.Task[str | None]:
        """One read per SKU cluster for the whole page (runs of the same product share it)."""
        task = names.get(sku)
        if task is None:
            task = asyncio.ensure_future(self._read_product_name(ctx, sku))
            names[sku] = task
        return task

    async def _read_product_name(self, ctx: TenantContext, sku: str) -> str | None:
        library = getattr(self.campaign_deps, "library", None) or self.library_deps
        repo = getattr(library, "repo", None)
        if repo is None:
            return None
        try:
            found = await repo.get_cluster(ctx, sku)
        except Exception as exc:  # noqa: BLE001 - fail soft
            logger.warning("run summary product name skipped: %s", type(exc).__name__)
            return None
        if found is None or found[0].tenantId != ctx.tenant_id:
            return None
        return _str_or_none((found[0].name or "").strip()[:80])

    async def _candidate_thumb(
        self,
        ctx: TenantContext,
        run: Run,
        source: str,
        block: dict[str, Any],
        result: dict[str, Any] | None,
    ) -> str | None:
        """Signed link of the chosen candidate: the result's chosen (final) candidate, else the
        seller's pick, else the best candidate by status (final, best, picked, ready)."""
        deps = self.campaign_deps
        pick = block.get("pick") or {}
        wanted = [
            (result or {}).get("candidateId"),
            (result or {}).get("pickedCandidateId"),
            pick.get("candidateId") if run.kind == "campaign" else None,
        ]
        for candidate_id in dict.fromkeys(c for c in wanted if isinstance(c, str) and c):
            doc = await deps.repo.get_doc(ctx, candidate_id, "campaign_candidate")
            if self._usable(doc, source):
                return await self._link(ctx, doc)
        if run.state == "queued":
            return None
        docs = await deps.repo.list_run_docs(ctx, source, "campaign_candidate")
        usable = [d for d in docs if self._usable(d, source)]
        if not usable:
            return None
        usable.sort(
            key=lambda d: (
                _STATUS_RANK.get(d.get("status", ""), 9),
                -int(d.get("loop", 0)),
                int(d.get("index", 0)),
            )
        )
        return await self._link(ctx, usable[0])

    @staticmethod
    def _usable(doc: dict[str, Any] | None, source: str) -> bool:
        return (
            doc is not None
            and doc.get("runId") == source
            and bool(doc.get("workingRef"))
            and doc.get("status") != "blocked"
            and doc.get("safety") != "blocked"
        )

    async def _link(self, ctx: TenantContext, doc: dict[str, Any]) -> str:
        url, _expires = await self.campaign_deps.storage.read_link(ctx, doc["workingRef"])
        return url

    # Library ingest runs ------------------------------------------------------------------------

    async def _ingest_thumb(self, ctx: TenantContext, run: Run) -> str | None:
        from app.library.storage import thumb_link

        deps = self.library_deps
        asset_ids = [a for a in (run.input or {}).get("assetIds") or [] if isinstance(a, str)]
        for asset_id in asset_ids[:INGEST_ASSET_PROBE]:
            found = await deps.repo.get_asset(ctx, asset_id)
            if found is None or found[0].tenantId != ctx.tenant_id:
                continue
            link = await thumb_link(deps.blobs, ctx, found[0])
            if link:
                return link
        return None
