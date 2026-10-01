"""Tenant health service (T032, T057, T062, T042, T052, T082).

Every function takes the caller `TenantContext`; the tenant never comes from the request. Records
of the query window and its previous period are loaded once per tenant and window (cached), then
reduced per section. Each section runs under a `jr.health.<section>` span and a 20 s timeout
(`HEALTH_COMPUTE_TIMEOUT`). Read-only: the export writes one `health.exported` audit entry.
"""

from __future__ import annotations

import asyncio
import re
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime, timedelta
from typing import TYPE_CHECKING, Any, Literal

from app.brand.repository import brand_id_for
from app.core.errors import JrError
from app.core.ids import iso
from app.health.cache import HealthCache, cache_key
from app.health.config import HealthConfig
from app.health.eval_tile import eval_tile
from app.health.models import (
    EngineBreakdown,
    EvalTile,
    ExportDataset,
    ExportHeader,
    ExportSheet,
    FilterOption,
    FinalCompliance,
    HealthFilterOptions,
    HealthQueryView,
    MetricValue,
    OccurrencePage,
    RulePage,
    SafetyEventPage,
    SellerHealthCard,
    TenantHealthSnapshot,
)
from app.health.query import (
    RULE_ID_RE,
    HealthQuery,
    Window,
    parse_query,
    today_jakarta,
)
from app.health.reducers.cost import FxTable, averaged, cost, run_costs
from app.health.reducers.credits import credits
from app.health.reducers.engines import engine_rows
from app.health.reducers.latency import latency
from app.health.reducers.percentiles import metric
from app.health.reducers.quality import QualityResult, quality, series
from app.health.reducers.refusals import refusals
from app.health.reducers.rules import occurrence_rows, occurrences, rule_rows
from app.health.reducers.safety import safety, safety_event_records, safety_event_rows
from app.health.reducers.scope import slice_records
from app.health.reducers.value import approved_assets, value
from app.health.sources import HealthRecords
from app.health.telemetry import health_span

if TYPE_CHECKING:
    from app.tenancy.context import TenantContext

SECTION_TIMEOUT_SECONDS = 20.0
PAGE_SIZES = (20, 50, 100)
ExportFormat = Literal["csv", "xlsx", "pdf"]


def known_rule_ids() -> frozenset[str]:
    """Rule ids named in the shipped rule and Guardian configuration (for `RULE_NOT_FOUND`)."""
    from app.core.config import SERVICE_ROOT

    found: set[str] = set()
    token = re.compile(r"\b[A-Z][A-Z0-9]{1,9}(?:-[A-Z0-9]{1,10}){1,3}\b")
    for path in (SERVICE_ROOT / "config").rglob("*.yaml"):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        found.update(t for t in token.findall(text) if RULE_ID_RE.match(t))
    return frozenset(found)


def slug(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:30] or "tenant"


def paginate(items: list[Any], page: int, page_size: int) -> list[Any]:
    start = (page - 1) * page_size
    return items[start : start + page_size]


class Sectioned:
    """Shared cache, span and timeout plumbing for the tenant and operator services."""

    cache: HealthCache
    config: HealthConfig

    async def _cached(
        self,
        tenant_key: str,
        section: str,
        query: dict[str, Any],
        ttl: float,
        fn: Callable[[], Awaitable[Any]],
        *,
        force: bool = False,
        span_tenant: str | None = None,
    ) -> tuple[Any, bool]:
        key = cache_key(tenant_key, section, query, self.config.definitions_version)
        with health_span(section, span_tenant) as current:

            async def compute() -> Any:
                try:
                    return await asyncio.wait_for(fn(), timeout=SECTION_TIMEOUT_SECONDS)
                except TimeoutError as exc:
                    raise JrError("HEALTH_COMPUTE_TIMEOUT", details={"section": section}) from exc

            value, hit = await self.cache.get_or_compute(key, ttl, compute, force=force)
            records = value.count() if isinstance(value, HealthRecords) else None
            truncated = value.truncated if isinstance(value, HealthRecords) else None
            current.set(cache_hit=hit, records=records, truncated=truncated)
        return value, hit


class HealthService(Sectioned):
    def __init__(
        self,
        sources: Any,
        config: HealthConfig,
        fx: FxTable,
        catalog: Any,
        channels: Any,
        audit: Any,
        cache: HealthCache | None = None,
    ) -> None:
        self.sources = sources
        self.config = config
        self.fx = fx
        self.catalog = catalog
        self.channels = channels
        self.audit = audit
        m = config.metrics
        self.cache = cache or HealthCache(m.cache_entries, m.refresh_min_seconds)
        self._rule_ids: frozenset[str] | None = None
        self.today: Callable[[], date] = today_jakarta

    # Query ------------------------------------------------------------------------------------

    async def brand_docs(self, ctx: TenantContext) -> list[dict[str, Any]]:
        return await self.sources.brands(ctx)

    async def parse(
        self,
        ctx: TenantContext,
        frm: str | None,
        to: str | None,
        brand_id: str | None = None,
        channel_id: str | None = None,
        engine_id: str | None = None,
    ) -> HealthQuery:
        own = {str(b["id"]) for b in await self.brand_docs(ctx)} | {brand_id_for(ctx.tenant_id)}
        m = self.config.metrics
        return parse_query(
            frm,
            to,
            brand_id,
            channel_id,
            engine_id,
            default_days=m.default_days,
            max_days=m.max_days,
            tenant_brand_ids=own,
            known_channel=self._known_channel,
            normalize_engine=self._normalize_engine,
            today=self.today(),
        )

    def _known_channel(self, channel_id: str) -> bool:
        return bool(self.channels is None or self.channels.has(channel_id))

    def _normalize_engine(self, engine_id: str) -> str | None:
        return self.catalog.normalize(engine_id) if self.catalog is not None else engine_id

    def _is_preview(self, engine_id: str) -> bool:
        try:
            return bool(self.catalog.config(engine_id).preview)
        except (KeyError, AttributeError):
            return False

    # Records ----------------------------------------------------------------------------------

    def _audit_actions(self) -> list[str]:
        m = self.config.metrics
        return sorted(m.refusal_actions | m.safety_audit_actions)

    async def records(
        self, ctx: TenantContext, window: Window, force: bool = False
    ) -> HealthRecords:
        async def load() -> HealthRecords:
            return await self.sources.load(ctx, window, self._audit_actions())

        value, _ = await self._cached(
            ctx.tenant_id,
            "records",
            {"from": window.first.isoformat(), "to": window.last.isoformat()},
            self.config.metrics.tenant_ttl,
            load,
            force=force,
            span_tenant=ctx.tenant_id,
        )
        return value

    async def _periods(
        self, ctx: TenantContext, query: HealthQuery, force: bool = False
    ) -> tuple[HealthRecords, HealthRecords, HealthRecords]:
        window = query.window
        rec = await self.records(ctx, window.previous().union(window), force)
        tenant_brand = brand_id_for(ctx.tenant_id)
        current = slice_records(rec, window, query, tenant_brand)
        previous = slice_records(rec, window.previous(), query, tenant_brand)
        return rec, current, previous

    def _quality(self, rec: HealthRecords) -> QualityResult:
        m = self.config.metrics
        return quality(
            rec.runs,
            rec.verdicts,
            rec.composed,
            platform_codes=m.platform_failure_codes,
            fidelity_rule_ids=m.fidelity_rule_ids,
        )

    def _safety(self, rec: HealthRecords):
        m = self.config.metrics
        return safety(
            rec.generations,
            rec.verdicts,
            rec.audit,
            image_actions=m.image_safety_actions,
            gates=m.safety_gates,
            audit_actions=m.safety_audit_actions,
        )

    # Snapshot ---------------------------------------------------------------------------------

    def compute_snapshot(
        self, rec: HealthRecords, cur: HealthRecords, prev: HealthRecords, query: HealthQuery
    ) -> TenantHealthSnapshot:
        m = self.config.metrics
        cq, pq = self._quality(cur), self._quality(prev)
        assets, prev_assets = (
            approved_assets(r.composed, r.results, r.approvals) for r in (cur, prev)
        )
        costs = run_costs(cur.usage, self.fx)
        cost_n = len(averaged(cur.runs, costs))
        c_cost = cost(cur.runs, cur.usage, len(assets), self.fx, m.overrun_pct)
        p_cost = cost(prev.runs, prev.usage, len(prev_assets), self.fx, m.overrun_pct)
        c_ref = refusals(cur.audit, cur.runs, m.refusal_actions)
        p_ref = refusals(prev.audit, prev.runs, m.refusal_actions)
        c_saf, p_saf = self._safety(cur), self._safety(prev)
        c_lat, p_lat = latency(cq.runs), latency(pq.runs)
        cred = credits(rec.balance, cur.entries)
        targets = m.eval_targets
        small = m.small_n
        summary: list[MetricValue] = [
            metric(
                "runs",
                cq.campaign_runs,
                cq.campaign_runs,
                pq.campaign_runs,
                "count",
                small_n=small,
                rate_like=False,
            ),
            metric(
                "first_pass",
                cq.first_pass,
                cq.first_pass_n,
                pq.first_pass,
                "ratio",
                small_n=small,
                target=targets["firstPass"],
            ),
            metric(
                "final",
                cq.final,
                cq.final_n,
                pq.final,
                "ratio",
                small_n=small,
                target=targets["final"],
            ),
            metric("avg_loops", cq.avg_loops, cq.loops_n, pq.avg_loops, "loops", small_n=small),
            metric("rubric", cq.rubric, cq.rubric_n, pq.rubric, "score", small_n=small),
            metric("slop", cq.slop, cq.slop_n, pq.slop, "score", small_n=small),
            metric(
                "fidelity",
                cq.fidelity.rate,
                cq.fidelity.n,
                pq.fidelity.rate,
                "ratio",
                small_n=small,
            ),
            metric("refusal_rate", c_ref.rate, c_ref.n, p_ref.rate, "ratio", small_n=small),
            metric(
                "safety_events",
                c_saf.total,
                cq.campaign_runs,
                p_saf.total,
                "count",
                small_n=small,
                rate_like=False,
            ),
            metric(
                "cost_per_run",
                c_cost.perRunUsd,
                cost_n,
                p_cost.perRunUsd,
                "usd",
                small_n=small,
                rate_like=False,
            ),
            metric(
                "cost_per_asset",
                c_cost.perAssetUsd,
                len(assets),
                p_cost.perAssetUsd,
                "usd",
                small_n=small,
                rate_like=False,
            ),
            metric(
                "credits_available",
                cred.available,
                1,
                None,
                "credits",
                small_n=small,
                rate_like=False,
            ),
            metric("latency_p50", c_lat.p50Ms, c_lat.n, p_lat.p50Ms, "ms", small_n=small),
            metric("latency_p95", c_lat.p95Ms, c_lat.n, p_lat.p95Ms, "ms", small_n=small),
        ]
        return TenantHealthSnapshot(
            query=HealthQueryView(**query.view()),
            computedAt=iso(),
            cached=False,
            definitionsVersion=self.config.definitions_version,
            summary=summary,
            series=series(cq, query.window.dates()),
            slopBands=cq.bands,
            fidelity=cq.fidelity,
            refusals=c_ref,
            safety=c_saf,
            cost=c_cost,
            credits=cred,
            latency=c_lat,
            value=value(
                assets, costs, self.config.value.baseline_idr_per_asset, self.config.value.version
            ),
            truncated=rec.truncated,
        )

    async def tenant_snapshot(
        self, ctx: TenantContext, query: HealthQuery, force: bool = False
    ) -> TenantHealthSnapshot:
        async def compute() -> TenantHealthSnapshot:
            rec, cur, prev = await self._periods(ctx, query, force)
            return self.compute_snapshot(rec, cur, prev, query)

        snap, hit = await self._cached(
            ctx.tenant_id,
            "overview",
            query.canonical(),
            self.config.metrics.tenant_ttl,
            compute,
            force=force,
            span_tenant=ctx.tenant_id,
        )
        return snap.model_copy(update={"cached": hit})

    # Options ----------------------------------------------------------------------------------

    async def options(self, ctx: TenantContext) -> HealthFilterOptions:
        m = self.config.metrics
        today = self.today()
        window = Window(today - timedelta(days=m.max_days - 1), today)
        brands = [
            FilterOption(
                id=str(b["id"]),
                labelKey=None,
                label=b.get("name"),
                archived=bool(b.get("archived")),
                preview=False,
            )
            for b in await self.brand_docs(ctx)
        ]
        channels = []
        for channel_id in await self.sources.channels_used(ctx, window):
            label_key = None
            if self.channels is not None and self.channels.has(channel_id):
                label_key = self.channels.get(channel_id).labelKey
            channels.append(
                FilterOption(id=channel_id, labelKey=label_key, label=None, preview=False)
            )
        engines = []
        for engine_id in getattr(self.catalog, "allowlist", []) or []:
            cfg = self.catalog.config(engine_id)
            engines.append(
                FilterOption(id=engine_id, labelKey=cfg.label_key, label=None, preview=cfg.preview)
            )
        return HealthFilterOptions(
            brands=brands,
            channels=channels,
            engines=engines,
            periodPresets=m.presets,
            maxDays=m.max_days,
            defaultDays=m.default_days,
        )

    # Engines ----------------------------------------------------------------------------------

    async def engines(self, ctx: TenantContext, query: HealthQuery) -> EngineBreakdown:
        async def compute() -> EngineBreakdown:
            _, cur, _ = await self._periods(ctx, query)
            cq = self._quality(cur)
            rows = engine_rows(
                cur.runs,
                cur.generations,
                cur.usage,
                cq.runs,
                run_costs(cur.usage, self.fx),
                self.fx,
                self._is_preview,
            )
            if query.engine_id:
                rows = [r for r in rows if r.engineId == query.engine_id]
            return EngineBreakdown(
                query=HealthQueryView(**query.view()), computedAt=iso(), items=rows
            )

        result, _ = await self._cached(
            ctx.tenant_id,
            "engines",
            query.canonical(),
            self.config.metrics.tenant_ttl,
            compute,
            span_tenant=ctx.tenant_id,
        )
        return result

    # Rules ------------------------------------------------------------------------------------

    async def _rule_occurrences(self, ctx: TenantContext, query: HealthQuery):
        rec, cur, prev = await self._periods(ctx, query)
        return (
            rec,
            cur,
            occurrences(cur.runs, cur.verdicts, cur.confirmations),
            occurrences(prev.runs, prev.verdicts, prev.confirmations),
        )

    async def rules(
        self, ctx: TenantContext, query: HealthQuery, page: int = 1, page_size: int = 20
    ) -> RulePage:
        async def compute() -> list[Any]:
            _, _, cur, prev = await self._rule_occurrences(ctx, query)
            return rule_rows(cur, prev)

        rows, _ = await self._cached(
            ctx.tenant_id,
            "rules",
            query.canonical(),
            self.config.metrics.tenant_ttl,
            compute,
            span_tenant=ctx.tenant_id,
        )
        return RulePage(
            query=HealthQueryView(**query.view()),
            computedAt=iso(),
            items=paginate(rows, page, page_size),
            page=page,
            pageSize=page_size,
            total=len(rows),
        )

    def rule_known(self, rule_id: str) -> bool:
        if self._rule_ids is None:
            self._rule_ids = known_rule_ids()
        return rule_id in self._rule_ids

    async def occurrences(
        self,
        ctx: TenantContext,
        rule_id: str,
        query: HealthQuery,
        page: int = 1,
        page_size: int = 20,
    ) -> OccurrencePage:
        if not RULE_ID_RE.match(rule_id):
            raise JrError("RULE_NOT_FOUND")

        async def compute() -> list[Any]:
            rec, cur, occs, _ = await self._rule_occurrences(ctx, query)
            mine = [o for o in occs if o.rule_id == rule_id]
            brand = next(iter(rec.brands), None)
            brand_id = str(brand["id"]) if brand else brand_id_for(ctx.tenant_id)
            audit_by_asset = {
                str(d["composedAssetId"]): str(d["id"])
                for d in cur.asset_audits
                if d.get("composedAssetId")
            }
            audit_by_run = {
                str(d["runId"]): str(d["id"]) for d in cur.asset_audits if d.get("runId")
            }
            return occurrence_rows(
                mine,
                brand_id=query.brand_id or brand_id,
                brand_name=brand.get("name") if brand else None,
                composed_ids={str(d.get("id")) for d in cur.composed},
                audit_by_asset=audit_by_asset,
                audit_by_run=audit_by_run,
            )

        rows, _ = await self._cached(
            ctx.tenant_id,
            f"occurrences:{rule_id}",
            query.canonical(),
            self.config.metrics.tenant_ttl,
            compute,
            span_tenant=ctx.tenant_id,
        )
        if not rows and not self.rule_known(rule_id):
            raise JrError("RULE_NOT_FOUND")
        return OccurrencePage(
            query=HealthQueryView(**query.view()),
            computedAt=iso(),
            items=paginate(rows, page, page_size),
            page=page,
            pageSize=page_size,
            total=len(rows),
        )

    # Safety events ----------------------------------------------------------------------------

    async def safety_events(
        self,
        ctx: TenantContext,
        query: HealthQuery,
        source: str | None = None,
        severity: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> SafetyEventPage:
        """Deduplicated safety events of the query window with their run (FR-018)."""

        async def compute() -> list[dict[str, Any]]:
            _, cur, _ = await self._periods(ctx, query)
            m = self.config.metrics
            return safety_event_rows(
                safety_event_records(
                    cur.generations,
                    cur.verdicts,
                    cur.audit,
                    image_actions=m.image_safety_actions,
                    gates=m.safety_gates,
                    audit_actions=m.safety_audit_actions,
                )
            )

        rows, _ = await self._cached(
            ctx.tenant_id,
            "safety_events",
            query.canonical(),
            self.config.metrics.tenant_ttl,
            compute,
            span_tenant=ctx.tenant_id,
        )
        mine = [
            r
            for r in rows
            if (source is None or r["source"] == source)
            and (severity is None or r["severity"] == severity)
        ]
        return SafetyEventPage(
            query=HealthQueryView(**query.view()),
            computedAt=iso(),
            items=paginate(mine, page, page_size),
            page=page,
            pageSize=page_size,
            total=len(mine),
        )

    # Seller card ------------------------------------------------------------------------------

    @staticmethod
    def card_window(period: str, today: date | None = None) -> Window:
        today = today or today_jakarta()
        if period == "30d":
            return Window(today - timedelta(days=29), today)
        return Window(today.replace(day=1), today)

    async def seller_card(self, ctx: TenantContext, period: str = "month") -> SellerHealthCard:
        window = self.card_window(period, self.today())

        async def compute() -> SellerHealthCard:
            rec = await self.records(ctx, window)
            cur = slice_records(rec, window, None, brand_id_for(ctx.tenant_id))
            cq = self._quality(cur)
            assets = approved_assets(cur.composed, cur.results, cur.approvals)
            val = value(
                assets,
                run_costs(cur.usage, self.fx),
                self.config.value.baseline_idr_per_asset,
                self.config.value.version,
            )
            completed = any(rq.completed for rq in cq.runs.values())
            return SellerHealthCard(
                period=period,  # type: ignore[arg-type]
                computedAt=iso(),
                creditsAvailable=credits(rec.balance, []).available,
                assetsMade=len(assets),
                finalCompliance=FinalCompliance(passed=cq.final_passed, total=cq.final_n),
                moneySavedIdr=val.idr,
                modelVersion=self.config.value.version,
                empty=not completed and not assets,
            )

        card, _ = await self._cached(
            ctx.tenant_id,
            f"card:{period}",
            {"from": window.first.isoformat(), "to": window.last.isoformat()},
            self.config.metrics.tenant_ttl,
            compute,
            span_tenant=ctx.tenant_id,
        )
        return card

    # Eval tile --------------------------------------------------------------------------------

    async def eval_tile(self, ctx: TenantContext | None = None, operator: bool = False) -> EvalTile:
        async def compute() -> list[dict[str, Any]]:
            return await self.sources.platform_eval_summaries(limit=20)

        docs, _ = await self._cached(
            "_platform",
            "eval",
            {},
            self.config.metrics.tenant_ttl,
            compute,
            span_tenant=ctx.tenant_id if ctx is not None else None,
        )
        return eval_tile(docs, self.config.metrics.eval_targets, operator=operator)

    # Export -----------------------------------------------------------------------------------

    async def export_dataset(
        self, ctx: TenantContext, query: HealthQuery, fmt: ExportFormat
    ) -> ExportDataset:
        snap = await self.tenant_snapshot(ctx, query)
        engines = await self.engines(ctx, query)
        rules = await self.rules(ctx, query, 1, 100)
        await self.audit.record(
            ctx,
            "health.exported",
            target="tenant",
            after={"format": fmt, "scope": "tenant", "query": query.view()},
        )
        return tenant_export(ctx, query, snap, engines, rules)


def _sheet(name: str, keys: list[str], rows: list[dict[str, Any]], ns: str) -> ExportSheet:
    return ExportSheet(
        sheetName=name,
        headers=[ExportHeader(key=k, labelKey=f"{ns}.{k}") for k in keys],
        rows=[{k: row.get(k) for k in keys} for row in rows],
    )


def export_name(prefix: str, name: str, window_from: str, window_to: str) -> str:
    return f"{prefix}-{slug(name)}-{window_from}-{window_to}"[:80].strip("-")


def tenant_export(
    ctx: TenantContext,
    query: HealthQuery,
    snap: TenantHealthSnapshot,
    engines: EngineBreakdown,
    rules: RulePage,
) -> ExportDataset:
    """Sheets with the same values as the screen (summary, trends, engines, rules, cost)."""
    ns = "health.export.columns"
    summary = [m.model_dump() for m in snap.summary]
    cost_rows = (
        [
            {"item": k, "value": v}
            for k, v in snap.cost.model_dump().items()
            if not isinstance(v, dict)
        ]
        + [
            {"item": f"estimate.{k}", "value": v}
            for k, v in snap.cost.estimate.model_dump().items()
        ]
        + [{"item": f"credits.{k}", "value": v} for k, v in snap.credits.model_dump().items()]
    )
    view = query.view()
    return ExportDataset(
        fileBaseName=export_name(
            "kesehatan-brand", ctx.tenant.display_name or "tenant", view["from"], view["to"]
        ),
        titleKey="health.export.title.tenant",
        generatedAt=iso(),
        scope="tenant",
        labels=["health.export.labels.fromLedger", "health.export.labels.estimate"],
        sheets=[
            _sheet(
                "summary",
                ["metricId", "value", "n", "previous", "delta", "unit"],
                summary,
                ns,
            ),
            _sheet(
                "trends",
                [
                    "date",
                    "runs",
                    "firstPass",
                    "final",
                    "avgLoops",
                    "rubric",
                    "slop",
                    "p50Ms",
                    "p95Ms",
                ],
                [p.model_dump() for p in snap.series],
                ns,
            ),
            _sheet(
                "engines",
                [
                    "engineId",
                    "runs",
                    "images",
                    "firstPass",
                    "final",
                    "slopMean",
                    "renderP50Ms",
                    "renderP95Ms",
                    "costPerImageUsd",
                    "costPerImageIdr",
                    "costPerRunUsd",
                    "costPerRunIdr",
                    "fallbacks",
                    "throttled",
                    "safetyDiscards",
                ],
                [r.model_dump() for r in engines.items],
                ns,
            ),
            _sheet(
                "rules",
                [
                    "ruleId",
                    "severity",
                    "packId",
                    "occurrences",
                    "runs",
                    "fixedInPostShare",
                    "confirmations",
                    "previousOccurrences",
                    "delta",
                ],
                [r.model_dump() for r in rules.items],
                ns,
            ),
            _sheet("cost", ["item", "value"], cost_rows, ns),
        ],
    )


def utcnow() -> datetime:
    return datetime.now(UTC)
