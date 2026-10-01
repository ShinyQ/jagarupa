"""Tenant-prefixed projected source queries (T017, research R1, R2).

Every tenant function takes a `TenantContext` (never a raw tenant id) and issues its query with the
hierarchical partition prefix `partition_key=[ctx.tenant_id]` plus `c.tenantId = @t`, projected
fields only and a `createdAt` range. Reads stop at `maxDocsPerQuery` documents with `truncated`
set. Only `system_list_tenants` (operator enumeration of tenant docs, no content) and the platform
eval summaries (partition `_platform`) are outside a tenant partition.

Parameter conventions (also relied on by the recording test double): `@t` tenant, `@k` one type,
`@types` type list, `@from`/`@to` half-open `createdAt` range, `@actions` audit actions.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import timedelta
from typing import TYPE_CHECKING, Any

from app.health.query import Window, parse_ts, utc_iso

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

logger = logging.getLogger(__name__)

PLATFORM_PARTITION = "_platform"
USAGE_TYPES = ["image_usage", "text_usage", "knowledge_usage"]

RUN_FIELDS = (
    "c.id, c.tenantId, c.type, c.kind, c.state, c.createdAt, c.startedAt, c.endedAt, "
    "c.outcome, c.credits, c.image, c.campaign, c.brand"
)
VERDICT_FIELDS = (
    "c.id, c.tenantId, c.type, c.runId, c.subjectId, c.candidateId, c.stage, c.loop, "
    "c.attempt, c.channelId, c.engineId, c.verdict, c.createdAt"
)
ASSET_FIELDS = (
    "c.id, c.tenantId, c.type, c.runId, c.channelId, c.generationMode, c.status, c.approved, "
    "c.createdAt"
)
RESULT_FIELDS = "c.id, c.tenantId, c.type, c.runId, c.approval, c.createdAt"
GENERATION_FIELDS = (
    "c.id, c.tenantId, c.type, c.runId, c.engineId, c.fallbackFrom, c.attempts, c.waitMs, "
    "c.renderMs, c.safety, c.status, c.createdAt"
)
CONFIRMATION_FIELDS = (
    "c.id, c.tenantId, c.type, c.runId, c.ruleId, c.severity, c.stage, c.confirmedAt, c.createdAt"
)
USAGE_FIELDS = (
    "c.id, c.tenantId, c.type, c.runId, c.engineId, c.costUsd, c.usd, c.priceTableVersion, "
    "c.createdAt"
)
ENTRY_FIELDS = "c.id, c.tenantId, c.type, c.entryType, c.amount, c.runId, c.createdAt"
BALANCE_FIELDS = "c.id, c.tenantId, c.type, c.available, c.reserved"
AUDIT_FIELDS = "c.id, c.tenantId, c.type, c.action, c.target, c.after, c.createdAt"
ASSET_AUDIT_FIELDS = "c.id, c.tenantId, c.type, c.runId, c.composedAssetId, c.createdAt"
APPROVAL_FIELDS = "c.id, c.tenantId, c.type, c.runId, c.state, c.assets, c.createdAt"
BRAND_FIELDS = "c.id, c.tenantId, c.type, c.name, c.archived"
TENANT_FIELDS = "c.id, c.tenantId, c.type, c.displayName, c.plan, c.status, c.demo"


@dataclass
class HealthRecords:
    """Projected records of one tenant for a window (children fetched with one extra day)."""

    runs: list[dict[str, Any]] = field(default_factory=list)
    verdicts: list[dict[str, Any]] = field(default_factory=list)
    composed: list[dict[str, Any]] = field(default_factory=list)
    results: list[dict[str, Any]] = field(default_factory=list)
    generations: list[dict[str, Any]] = field(default_factory=list)
    confirmations: list[dict[str, Any]] = field(default_factory=list)
    usage: list[dict[str, Any]] = field(default_factory=list)
    entries: list[dict[str, Any]] = field(default_factory=list)
    audit: list[dict[str, Any]] = field(default_factory=list)
    asset_audits: list[dict[str, Any]] = field(default_factory=list)
    approvals: list[dict[str, Any]] = field(default_factory=list)
    brands: list[dict[str, Any]] = field(default_factory=list)
    balance: dict[str, Any] | None = None
    truncated: bool = False

    def count(self) -> int:
        return sum(len(v) for v in vars(self).values() if isinstance(v, list))


class CosmosHealthSources:
    """Read-only access to the containers the dashboard aggregates. `approvals` is optional until
    feature 010 provisions it."""

    def __init__(
        self,
        runs: Any,
        usage_ledger: Any,
        audit: Any,
        brands: Any,
        tenants: Any,
        approvals: Any = None,
        max_docs: int = 20000,
    ) -> None:
        self._runs = runs
        self._ledger = usage_ledger
        self._audit = audit
        self._brands = brands
        self._tenants = tenants
        self._approvals = approvals
        self.max_docs = max_docs

    async def _tenant_query(
        self,
        container: Any,
        ctx: TenantContext,
        select: str,
        where: str,
        params: list[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], bool]:
        sql = f"SELECT {select} FROM c WHERE c.tenantId = @t AND {where}"
        items = container.query_items(
            sql,
            parameters=[{"name": "@t", "value": ctx.tenant_id}, *params],
            partition_key=[ctx.tenant_id],
        )
        out: list[dict[str, Any]] = []
        truncated = False
        async for doc in items:
            if len(out) >= self.max_docs:
                truncated = True
                break
            if doc.get("tenantId") != ctx.tenant_id:
                continue
            out.append({k: v for k, v in doc.items() if not k.startswith("_")})
        return out, truncated

    @staticmethod
    def _range(start: str, end: str) -> list[dict[str, Any]]:
        return [{"name": "@from", "value": start}, {"name": "@to", "value": end}]

    async def _typed(
        self,
        container: Any,
        ctx: TenantContext,
        select: str,
        doc_type: str,
        start: str,
        end: str,
    ) -> tuple[list[dict[str, Any]], bool]:
        return await self._tenant_query(
            container,
            ctx,
            select,
            "c.type = @k AND c.createdAt >= @from AND c.createdAt < @to",
            [{"name": "@k", "value": doc_type}, *self._range(start, end)],
        )

    async def load(
        self, ctx: TenantContext, window: Window, audit_actions: list[str]
    ) -> HealthRecords:
        """All records of the tenant for `window`: runs by creation day; child records (verdicts,
        assets, generations, usage, audit) with one extra day so runs ending after midnight keep
        their children. Callers attribute children through run ids."""
        start, end = window.start, window.end
        child_end_dt = parse_ts(end)
        assert child_end_dt is not None
        child_end = utc_iso(child_end_dt + timedelta(days=1))
        typed = [
            ("verdicts", self._runs, VERDICT_FIELDS, "guardian_verdict"),
            ("composed", self._runs, ASSET_FIELDS, "composed_asset"),
            ("results", self._runs, RESULT_FIELDS, "campaign_result"),
            ("generations", self._runs, GENERATION_FIELDS, "image_generation"),
            ("confirmations", self._runs, CONFIRMATION_FIELDS, "rule_confirmation"),
            ("asset_audits", self._audit, ASSET_AUDIT_FIELDS, "asset_audit_record"),
        ]
        if self._approvals is not None:
            typed.append(("approvals", self._approvals, APPROVAL_FIELDS, "approval_request"))
        jobs: dict[str, Any] = {
            "runs": self._typed(self._runs, ctx, RUN_FIELDS, "run", start, end),
            "entries": self._typed(self._ledger, ctx, ENTRY_FIELDS, "credit_entry", start, end),
            "usage": self._tenant_query(
                self._ledger,
                ctx,
                USAGE_FIELDS,
                "ARRAY_CONTAINS(@types, c.type) AND c.createdAt >= @from AND c.createdAt < @to",
                [{"name": "@types", "value": USAGE_TYPES}, *self._range(start, child_end)],
            ),
            "audit": self._tenant_query(
                self._audit,
                ctx,
                AUDIT_FIELDS,
                "c.type = @k AND ARRAY_CONTAINS(@actions, c.action) "
                "AND c.createdAt >= @from AND c.createdAt < @to",
                [
                    {"name": "@k", "value": "audit_entry"},
                    {"name": "@actions", "value": sorted(audit_actions)},
                    *self._range(start, child_end),
                ],
            ),
        }
        for name, container, select, doc_type in typed:
            jobs[name] = self._typed(container, ctx, select, doc_type, start, child_end)
        results = await asyncio.gather(*jobs.values())
        rec = HealthRecords()
        for name, (docs, _) in zip(jobs, results, strict=True):
            setattr(rec, name, docs)
        rec.brands = await self.brands(ctx)
        rec.balance = await self.balance(ctx)
        rec.truncated = any(flag for _, flag in results)
        return rec

    async def brands(self, ctx: TenantContext) -> list[dict[str, Any]]:
        docs, _ = await self._tenant_query(
            self._brands, ctx, BRAND_FIELDS, "c.type = @k", [{"name": "@k", "value": "brand"}]
        )
        return docs

    async def balance(self, ctx: TenantContext) -> dict[str, Any] | None:
        docs, _ = await self._tenant_query(
            self._ledger,
            ctx,
            BALANCE_FIELDS,
            "c.type = @k",
            [{"name": "@k", "value": "credit_balance"}],
        )
        return docs[0] if docs else None

    async def channels_used(self, ctx: TenantContext, window: Window) -> list[str]:
        docs, _ = await self._typed(
            self._runs, ctx, "c.tenantId, c.channelId", "composed_asset", window.start, window.end
        )
        return sorted({d["channelId"] for d in docs if d.get("channelId")})

    # Platform scope ---------------------------------------------------------------------------

    async def platform_eval_summaries(self, limit: int = 20) -> list[dict[str, Any]]:
        """Eval summaries (016) in the `_platform` partition of `tenants`; no tenant content."""
        items = self._tenants.query_items(
            "SELECT * FROM c WHERE c.tenantId = @p AND c.type = @k",
            parameters=[
                {"name": "@p", "value": PLATFORM_PARTITION},
                {"name": "@k", "value": "eval_summary"},
            ],
            partition_key=PLATFORM_PARTITION,
        )
        out: list[dict[str, Any]] = []
        async for doc in items:
            if doc.get("tenantId") != PLATFORM_PARTITION:
                continue
            out.append({k: v for k, v in doc.items() if not k.startswith("_")})
        out.sort(key=lambda d: str(d.get("completedAt") or ""), reverse=True)
        return out[: max(limit, 0)]

    async def system_list_tenants(self) -> list[dict[str, Any]]:
        """Operator enumeration of tenant docs (names and plans only, never content). The only
        cross-partition query of the health slice; per-tenant reads then use tenant contexts."""
        items = self._tenants.query_items(
            f"SELECT {TENANT_FIELDS} FROM c WHERE c.type = @k",
            parameters=[{"name": "@k", "value": "tenant"}],
        )
        out = []
        async for doc in items:
            tenant_id = str(doc.get("tenantId") or "")
            if tenant_id.startswith("t-"):
                out.append({k: v for k, v in doc.items() if not k.startswith("_")})
        return sorted(out, key=lambda d: d["tenantId"])
