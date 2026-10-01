"""Operator health view (T072, T082, research R9, R13, FR-005, FR-006, FR-043 to FR-046).

Access: `require_platform_ops` needs a verified caller, the web-set `X-JR-Platform-Ops: 1`, a
non-demo session and the caller's user id on the api copy of `PLATFORM_OPS_ALLOWLIST`; anything
else is `OPS_FORBIDDEN` and audited as `health.ops_refused` in the `_platform` audit partition.
Operators need no tenant membership. Tenant partitions are enumerated server-side from `tenants`
and read one by one with a per-tenant system context (never from request ids). Responses carry
aggregates only: no brief text, prompts, image refs, finding text, asset links or member ids.
Tenants in `excludedTenantIds` (health_metrics.yaml, the 016 eval tenant `t-jr-eval`) are left
out of platform totals, the tenant table, engine quota rows and exports; only the budget counts
their spend.
"""

from __future__ import annotations

import calendar
from dataclasses import dataclass, field
from typing import Annotated, Any

from fastapi import Depends, Header, Request

from app.core.caller_auth import CallerIdentity, get_caller
from app.core.errors import JrError
from app.core.ids import iso
from app.health.models import (
    BudgetStatus,
    EngineQuotaRow,
    ExportDataset,
    MetricValue,
    OperatorHealthSnapshot,
    OperatorQueryView,
    OperatorTenantPage,
    OperatorTenantRow,
)
from app.health.query import (
    ENGINE_ID_RE,
    PLAN_RE,
    HealthQuery,
    Window,
    check_pattern,
    parse_ts,
    parse_window,
)
from app.health.reducers.cost import FxTable, averaged, cost, entry_usd, run_costs
from app.health.reducers.credits import credits
from app.health.reducers.latency import latency
from app.health.reducers.percentiles import int_or_none, metric, nearest_rank, rate
from app.health.reducers.quality import quality
from app.health.reducers.refusals import refusals
from app.health.reducers.scope import slice_records
from app.health.reducers.value import approved_assets
from app.health.service import HealthService, Sectioned, _sheet, export_name, paginate
from app.health.sources import PLATFORM_PARTITION, HealthRecords
from app.tenancy.context import TenantContext
from app.tenancy.models import Tenant

OPS_HEADER = "X-JR-Platform-Ops"
SORTS = ("mtdUsd", "runs", "finalCompliance", "safetyEvents", "lastActivityAt")
PLATFORM_TENANT = Tenant(tenant_id=PLATFORM_PARTITION, display_name="platform")


def platform_context(user_id: str, request_id: str, demo: bool = False) -> TenantContext:
    """Audit-only context for the `_platform` partition (no tenant data is read with it)."""
    return TenantContext(
        tenant_id=PLATFORM_PARTITION,
        user_id=user_id,
        tenant=PLATFORM_TENANT,
        roles=(),
        demo=demo,
        request_id=request_id,
    )


@dataclass(frozen=True)
class OpsContext:
    user_id: str
    request_id: str
    audit_ctx: TenantContext


async def require_platform_ops(
    request: Request,
    caller: Annotated[CallerIdentity, Depends(get_caller)],
    x_jr_platform_ops: Annotated[
        str | None,
        Header(
            alias=OPS_HEADER,
            description="Set by the web tier only when the signed session carries platformOps; "
            "the api re-checks the allowlist",
        ),
    ] = None,
) -> OpsContext:
    services = request.app.state.services
    audit_ctx = platform_context(caller.user_id, caller.request_id, caller.demo)
    reason = None
    if caller.demo:
        reason = "demo_session"
    elif (x_jr_platform_ops or "").strip() != "1":
        reason = "missing_flag"
    elif caller.user_id.lower() not in services.settings.platform_ops_ids:
        reason = "not_allowlisted"
    if reason is not None:
        await services.audit.record(
            audit_ctx, "health.ops_refused", target="platform", after={"reason": reason}
        )
        raise JrError("OPS_FORBIDDEN")
    return OpsContext(caller.user_id, caller.request_id, audit_ctx)


OpsCtx = Annotated[OpsContext, Depends(require_platform_ops)]


@dataclass(frozen=True)
class OpsQuery:
    window: Window
    engine_id: str | None = None
    plan: str | None = None

    def view(self) -> dict[str, str | None]:
        return {
            "from": self.window.first.isoformat(),
            "to": self.window.last.isoformat(),
            "engineId": self.engine_id,
            "plan": self.plan,
        }


@dataclass
class TenantAgg:
    tenant_id: str
    name: str
    plan: str
    cur: HealthRecords
    prev: HealthRecords
    mtd: HealthRecords
    last_activity: str | None
    balance: dict[str, Any] | None = None
    extras: dict[str, Any] = field(default_factory=dict)
    # `excludedTenantIds` of health_metrics.yaml (016 eval tenant): budget only, never shown.
    excluded: bool = False


def _shown(aggs: list[TenantAgg]) -> list[TenantAgg]:
    """Tenants of platform totals, the tenant table, engine quota rows and exports (016 T020).

    The budget keeps every tenant: it mirrors `budget-jr-{env}`, which also pays for eval runs.
    """
    return [a for a in aggs if not a.excluded]


def _merge(parts: list[HealthRecords]) -> HealthRecords:
    merged = HealthRecords()
    for name, value in vars(merged).items():
        if isinstance(value, list):
            setattr(merged, name, [d for p in parts for d in getattr(p, name)])
    merged.truncated = any(p.truncated for p in parts)
    return merged


def _minute(iso_ts: str | None) -> str | None:
    parsed = parse_ts(iso_ts)
    return parsed.strftime("%Y-%m-%dT%H:%M") if parsed else None


class OperatorHealthService(Sectioned):
    def __init__(
        self,
        tenant_service: HealthService,
        sources: Any,
        audit: Any,
        settings: Any,
    ) -> None:
        self.health = tenant_service
        self.sources = sources
        self.audit = audit
        self.settings = settings
        self.config = tenant_service.config
        self.cache = tenant_service.cache
        self.fx: FxTable = tenant_service.fx
        self.catalog = tenant_service.catalog

    # Query ------------------------------------------------------------------------------------

    def parse(
        self, frm: str | None, to: str | None, engine_id: str | None, plan: str | None
    ) -> OpsQuery:
        m = self.config.metrics
        window = parse_window(
            frm, to, default_days=m.default_days, max_days=m.max_days, today=self.health.today()
        )
        engine = check_pattern(engine_id, ENGINE_ID_RE, "engineId")
        if engine is not None:
            engine = self.health._normalize_engine(engine)
            if engine is None:
                raise JrError("HEALTH_FILTER_INVALID", details={"field": "engineId"})
        return OpsQuery(window, engine, check_pattern(plan, PLAN_RE, "plan"))

    # Per-tenant aggregation --------------------------------------------------------------------

    def month_window(self) -> Window:
        today = self.health.today()
        return Window(today.replace(day=1), today)

    async def _tenant_aggs(self, query: OpsQuery, force: bool = False) -> list[TenantAgg]:
        async def compute() -> list[TenantAgg]:
            docs = await self.sources.system_list_tenants()
            if query.plan:
                docs = [d for d in docs if d.get("plan") == query.plan]
            month = self.month_window()
            window = query.window
            span = window.previous().union(window).union(month)
            hq = HealthQuery(window, engine_id=query.engine_id)
            excluded = self.config.metrics.excluded_tenant_ids
            out = []
            for doc in docs:
                tenant = Tenant(
                    tenant_id=doc["tenantId"],
                    display_name=doc.get("displayName") or doc["tenantId"],
                    plan=doc.get("plan") or "free",
                    status=doc.get("status") or "active",
                    demo=bool(doc.get("demo")),
                )
                ctx = TenantContext.system_for(tenant)
                rec = await self.health.records(ctx, span, force)
                created = [str(r.get("createdAt")) for r in rec.runs if r.get("createdAt")]
                out.append(
                    TenantAgg(
                        tenant_id=tenant.tenant_id,
                        name=tenant.display_name,
                        plan=tenant.plan,
                        cur=slice_records(rec, window, hq, None),
                        prev=slice_records(
                            rec,
                            window.previous(),
                            HealthQuery(window.previous(), engine_id=query.engine_id),
                            None,
                        ),
                        mtd=slice_records(rec, month, None, None),
                        last_activity=max(created) if created else None,
                        balance=rec.balance,
                        excluded=tenant.tenant_id in excluded,
                    )
                )
            return out

        aggs, _ = await self._cached(
            PLATFORM_PARTITION,
            "ops:tenants-base",
            query.view(),
            self.config.metrics.operator_ttl,
            compute,
            force=force,
        )
        return aggs

    # Overview ---------------------------------------------------------------------------------

    def _platform_metrics(self, cur: HealthRecords, prev: HealthRecords) -> list[MetricValue]:
        m = self.config.metrics
        small = m.small_n

        def q(rec: HealthRecords):
            return quality(
                rec.runs,
                rec.verdicts,
                rec.composed,
                platform_codes=m.platform_failure_codes,
                fidelity_rule_ids=m.fidelity_rule_ids,
            )

        cq, pq = q(cur), q(prev)
        c_assets = len(approved_assets(cur.composed, cur.results, cur.approvals))
        p_assets = len(approved_assets(prev.composed, prev.results, prev.approvals))
        c_cost = cost(cur.runs, cur.usage, c_assets, self.fx, m.overrun_pct)
        p_cost = cost(prev.runs, prev.usage, p_assets, self.fx, m.overrun_pct)
        c_ref = refusals(cur.audit, cur.runs, m.refusal_actions)
        p_ref = refusals(prev.audit, prev.runs, m.refusal_actions)
        c_saf, p_saf = self.health._safety(cur), self.health._safety(prev)
        c_lat, p_lat = latency(cq.runs), latency(pq.runs)
        t = m.eval_targets
        return [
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
                target=t["firstPass"],
            ),
            metric(
                "final", cq.final, cq.final_n, pq.final, "ratio", small_n=small, target=t["final"]
            ),
            metric("avg_loops", cq.avg_loops, cq.loops_n, pq.avg_loops, "loops", small_n=small),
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
            metric("latency_p50", c_lat.p50Ms, c_lat.n, p_lat.p50Ms, "ms", small_n=small),
            metric("latency_p95", c_lat.p95Ms, c_lat.n, p_lat.p95Ms, "ms", small_n=small),
            metric(
                "cost_per_run",
                c_cost.perRunUsd,
                len(averaged(cur.runs, run_costs(cur.usage, self.fx))),
                p_cost.perRunUsd,
                "usd",
                small_n=small,
                rate_like=False,
            ),
            metric(
                "cost_per_asset",
                c_cost.perAssetUsd,
                c_assets,
                p_cost.perAssetUsd,
                "usd",
                small_n=small,
                rate_like=False,
            ),
        ]

    def _mtd_cost(self, mtd: HealthRecords, month: Window) -> tuple[float, float]:
        usd = idr = 0.0
        for entry in mtd.usage:
            if not month.contains(entry.get("createdAt")):
                continue
            value = entry_usd(entry)
            usd += value
            idr += value * self.fx.fx(entry.get("priceTableVersion"))
        return usd, idr

    def _budget(self, aggs: list[TenantAgg]) -> BudgetStatus:
        month = self.month_window()
        budget = self.config.budget
        usd = idr = 0.0
        for agg in aggs:
            u, i = self._mtd_cost(agg.mtd, month)
            usd, idr = usd + u, idr + i
        today = month.last
        days = calendar.monthrange(today.year, today.month)[1]
        forecast = usd / month.days * days if month.days else usd
        pct = usd / budget.monthly_usd * 100 if budget.monthly_usd else 0.0
        state = "ok"
        for threshold, name in zip(
            sorted(budget.thresholds), ("warn50", "warn80", "over100"), strict=False
        ):
            if pct >= threshold:
                state = name
        return BudgetStatus(
            name=budget.name,
            monthlyUsd=budget.monthly_usd,
            mtdUsd=round(usd, 6),
            mtdIdr=round(idr, 0),
            forecastUsd=round(forecast, 6),
            pct=round(pct, 2),
            thresholdState=state,  # type: ignore[arg-type]
        )

    def _engine_quota(self, cur: HealthRecords) -> list[EngineQuotaRow]:
        by_engine: dict[str, list[dict[str, Any]]] = {}
        for gen in cur.generations:
            if gen.get("engineId"):
                by_engine.setdefault(str(gen["engineId"]), []).append(gen)
        fallbacks: dict[str, int] = {}
        for run in cur.runs:
            for switch in (run.get("image") or {}).get("switches") or []:
                source = switch.get("from") if isinstance(switch, dict) else None
                if source:
                    fallbacks[source] = fallbacks.get(source, 0) + 1
                    by_engine.setdefault(source, [])
        rows = []
        for engine, gens in sorted(by_engine.items()):
            minutes: dict[str, int] = {}
            for gen in gens:
                key = _minute(gen.get("createdAt"))
                if key:
                    minutes[key] = minutes.get(key, 0) + 1
            try:
                limit: int | None = int(self.catalog.rate(engine))
            except (KeyError, AttributeError):
                limit = None
            waits = [float(g.get("waitMs") or 0) for g in gens]
            rows.append(
                EngineQuotaRow(
                    engineId=engine,
                    preview=self.health._is_preview(engine),
                    requests=len(gens),
                    peakRpm=max(minutes.values(), default=0),
                    limitRpm=limit,
                    throttledShare=rate(
                        sum(1 for g in gens if int(g.get("attempts") or 1) > 1), len(gens)
                    ),
                    fallbacks=fallbacks.get(engine, 0),
                    queueP95Ms=int_or_none(nearest_rank(waits, 95)),
                )
            )
        return rows

    async def overview(
        self, ops: OpsContext, query: OpsQuery, force: bool = False
    ) -> OperatorHealthSnapshot:
        async def compute() -> OperatorHealthSnapshot:
            aggs = await self._tenant_aggs(query, force)
            shown = _shown(aggs)
            cur = _merge([a.cur for a in shown])
            prev = _merge([a.prev for a in shown])
            return OperatorHealthSnapshot(
                query=OperatorQueryView(**query.view()),
                computedAt=iso(),
                cached=False,
                definitionsVersion=self.config.definitions_version,
                platform=self._platform_metrics(cur, prev),
                budget=self._budget(aggs),
                engines=self._engine_quota(cur),
                eval=await self.health.eval_tile(None, operator=True),
                workbookAvailable=bool(self.settings.applicationinsights_connection_string),
                tenantsIncluded=len(shown),
            )

        snap, hit = await self._cached(
            PLATFORM_PARTITION,
            "ops:overview",
            query.view(),
            self.config.metrics.operator_ttl,
            compute,
            force=force,
        )
        await self.audit.record(
            ops.audit_ctx,
            "health.ops_viewed",
            target="platform",
            after={"section": "overview", "query": {**query.view(), "refresh": force}},
        )
        return snap.model_copy(update={"cached": hit})

    # Tenants ----------------------------------------------------------------------------------

    def _row(self, agg: TenantAgg) -> OperatorTenantRow:
        m = self.config.metrics
        month = self.month_window()
        cq = quality(
            agg.cur.runs,
            agg.cur.verdicts,
            agg.cur.composed,
            platform_codes=m.platform_failure_codes,
            fidelity_rule_ids=m.fidelity_rule_ids,
        )
        assets = len(approved_assets(agg.cur.composed, agg.cur.results, agg.cur.approvals))
        c_cost = cost(agg.cur.runs, agg.cur.usage, assets, self.fx, m.overrun_pct)
        used = credits(None, agg.mtd.entries).consumed
        available = credits(agg.balance, []).available
        pool = used + max(available, 0)
        mtd_usd, mtd_idr = self._mtd_cost(agg.mtd, month)
        return OperatorTenantRow(
            tenantId=agg.tenant_id,
            name=agg.name,
            plan=agg.plan,
            runs=cq.campaign_runs,
            creditsUsedMtd=used,
            creditsAvailable=available,
            quotaUsedPct=round(min(1.0, used / pool), 4) if pool else None,
            mtdUsd=round(mtd_usd, 6),
            mtdIdr=round(mtd_idr, 0),
            budgetUsd=self.config.budget.tenants.get(agg.tenant_id),
            costPerRunUsd=c_cost.perRunUsd,
            finalCompliance=cq.final,
            safetyEvents=self.health._safety(agg.cur).total,
            lastActivityAt=agg.last_activity,
        )

    async def tenant_rows(self, query: OpsQuery, sort: str) -> list[OperatorTenantRow]:
        rows = [self._row(a) for a in _shown(await self._tenant_aggs(query))]
        key = sort if sort in SORTS else "mtdUsd"
        present = [r for r in rows if getattr(r, key) is not None]
        missing = [r for r in rows if getattr(r, key) is None]
        present.sort(key=lambda r: getattr(r, key), reverse=True)
        return present + missing

    async def tenants(
        self, ops: OpsContext, query: OpsQuery, sort: str, page: int, page_size: int
    ) -> OperatorTenantPage:
        rows = await self.tenant_rows(query, sort)
        await self.audit.record(
            ops.audit_ctx,
            "health.ops_viewed",
            target="platform",
            after={
                "section": "tenants",
                "query": {**query.view(), "sort": sort, "page": page, "pageSize": page_size},
            },
        )
        return OperatorTenantPage(
            computedAt=iso(),
            items=paginate(rows, page, page_size),
            page=page,
            pageSize=page_size,
            total=len(rows),
        )

    # Export -----------------------------------------------------------------------------------

    async def export_dataset(self, ops: OpsContext, query: OpsQuery, fmt: str) -> ExportDataset:
        aggs = await self._tenant_aggs(query)
        shown = _shown(aggs)
        cur = _merge([a.cur for a in shown])
        prev = _merge([a.prev for a in shown])
        rows = await self.tenant_rows(query, "mtdUsd")
        budget = self._budget(aggs)
        await self.audit.record(
            ops.audit_ctx,
            "health.exported",
            target="platform",
            after={"format": fmt, "scope": "platform", "query": query.view()},
        )
        ns = "health.export.columns"
        view = query.view()
        return ExportDataset(
            fileBaseName=export_name("ops-kesehatan-brand", "platform", view["from"], view["to"]),
            titleKey="health.export.title.platform",
            generatedAt=iso(),
            scope="platform",
            labels=["health.export.labels.fromLedger"],
            sheets=[
                _sheet(
                    "platform",
                    ["metricId", "value", "n", "previous", "delta", "unit"],
                    [m.model_dump() for m in self._platform_metrics(cur, prev)],
                    ns,
                ),
                _sheet(
                    "tenants",
                    list(OperatorTenantRow.model_fields),
                    [r.model_dump() for r in rows],
                    ns,
                ),
                _sheet(
                    "engines",
                    list(EngineQuotaRow.model_fields),
                    [
                        {**r.model_dump(), "preview": "yes" if r.preview else "no"}
                        for r in self._engine_quota(cur)
                    ],
                    ns,
                ),
                _sheet(
                    "budget",
                    list(BudgetStatus.model_fields),
                    [budget.model_dump()],
                    ns,
                ),
            ],
        )


def valid_sort(value: str) -> str:
    return value if value in SORTS else "mtdUsd"
