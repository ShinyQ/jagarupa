import { Suspense } from "react";

import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowRight, HeartPulse } from "lucide-react";

import { EvalTile } from "@/components/health/eval-tile";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { ExportMenu } from "@/components/health/export-menu";
import { FilterBar } from "@/components/health/filter-bar";
import { RefreshButton } from "@/components/health/refresh-button";
import {
  SectionFrame,
  SectionSkeleton,
} from "@/components/health/section-frame";
import { PageContainer } from "@/components/layout/page-container";
import { BudgetCard } from "@/components/ops/budget-card";
import { EngineQuotaTable } from "@/components/ops/engine-quota-table";
import { OpsPageHeader } from "@/components/ops/ops-page-header";
import { OpsSummary } from "@/components/ops/ops-summary";
import { TenantSort, TenantTable } from "@/components/ops/tenant-table";
import { WorkbookLink } from "@/components/ops/workbook-link";
import { denseLink } from "@/components/ops/dense";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionResult } from "@/lib/actions/action-result";
import { readSession } from "@/lib/actions/auth/auth.repository";
import { getOpsHealthOverview } from "@/lib/actions/ops-health/get-overview";
import { listOpsTenantHealth } from "@/lib/actions/ops-health/list-tenants";
import { hasPlatformOps } from "@/lib/auth/ops";
import { periodLine } from "@/lib/health/labels.server";
import {
  type OpsView,
  parseOpsSearchParams,
  type RawSearchParams,
} from "@/lib/health/query-params";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { OPS_EVAL_HREF, OPS_HEALTH_HREF } from "@/lib/nav/ops-menu";
import type {
  OperatorHealthSnapshot,
  OperatorTenantPage,
} from "@/lib/types/health";

export async function generateMetadata() {
  const t = await getTranslations("ops");
  return { title: t("title") };
}

/** Plans an operator can filter by; labels come from `tenancy.plan.*`. */
const PLANS = ["free", "demo"] as const;

type OverviewResult = ActionResult<OperatorHealthSnapshot>;

/**
 * MII operator view (013 US9): platform totals, budget, engine quota, tenant
 * rows and the eval tile with its report link. Aggregates only (FR-006);
 * every load is audited by the api as `health.ops_viewed`.
 */
export default async function OpsHealthPage({
  searchParams,
}: {
  searchParams: Promise<RawSearchParams>;
}) {
  // Layouts and pages render in parallel: never call the operator paths
  // for a session the layout refuses (it reports the refusal itself).
  const session = await readSession();
  if (!hasPlatformOps(session)) return null;

  const view = parseOpsSearchParams(await searchParams);
  const [t, tPlan, rawLocale] = await Promise.all([
    getTranslations(),
    getTranslations("tenancy.plan"),
    getLocale(),
  ]);
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const { filters } = view;
  const overviewP = getOpsHealthOverview(filters, { refresh: view.refresh });
  const tenantsP = listOpsTenantHealth(
    filters,
    view.sort,
    view.page,
    view.pageSize,
  );
  const workbookUrl = process.env.OPS_WORKBOOK_URL?.trim() || null;
  const plans = PLANS.map((id) => ({ id, label: tPlan(id) }));
  const headerLines = [
    t("ops.export.scope"),
    periodLine(t, filters.from, filters.to, locale),
    t("ops.export.plan", {
      plan: filters.plan
        ? tPlan.has(filters.plan)
          ? tPlan(filters.plan)
          : filters.plan
        : t("ops.filters.allPlans"),
    }),
  ];

  return (
    <PageContainer size="full">
      <OpsPageHeader
        title={t("ops.title")}
        description={t("ops.intro")}
        icon={<HeartPulse />}
        actions={
          <>
            <Suspense fallback={null}>
              <Workbook overviewP={overviewP} url={workbookUrl} />
            </Suspense>
            <RefreshButton />
            <ExportMenu
              scope="platform"
              filters={filters}
              headerLines={headerLines}
            />
          </>
        }
      />
      <div className="flex flex-col gap-5">
        <Suspense fallback={<SectionSkeleton height={60} />}>
          <OpsFilters view={view} overviewP={overviewP} plans={plans} />
        </Suspense>
        <Suspense fallback={<SectionSkeleton height={248} />}>
          <OverviewKpis overviewP={overviewP} refresh={view.refresh} />
        </Suspense>
        <Suspense
          fallback={
            <SectionSkeleton title={t("ops.tenants.title")} height={200} />
          }
        >
          <Tenants tenantsP={tenantsP} view={view} />
        </Suspense>
        <Suspense fallback={<SectionSkeleton height={280} />}>
          <OverviewDetail overviewP={overviewP} />
        </Suspense>
      </div>
    </PageContainer>
  );
}

async function Workbook({
  overviewP,
  url,
}: {
  overviewP: Promise<OverviewResult>;
  url: string | null;
}) {
  const overview = await overviewP;
  const available = overview.ok ? overview.data.workbookAvailable : false;
  return <WorkbookLink url={available ? url : null} />;
}

async function OpsFilters({
  view,
  overviewP,
  plans,
}: {
  view: OpsView;
  overviewP: Promise<OverviewResult>;
  plans: { id: string; label: string }[];
}) {
  const overview = await overviewP;
  const engines = overview.ok
    ? overview.data.engines.map((row) => ({
        id: row.engineId,
        labelKey: null,
        label: row.engineId,
        archived: false,
        preview: row.preview,
      }))
    : [];
  return (
    <FilterBar
      key={`${view.period}-${view.filters.from}-${view.filters.to}`}
      pathname={OPS_HEALTH_HREF}
      period={view.period}
      filters={view.filters}
      plans={plans}
      engines={engines}
      sort={view.sort}
    />
  );
}

async function OverviewKpis({
  overviewP,
  refresh,
}: {
  overviewP: Promise<OverviewResult>;
  refresh: boolean;
}) {
  const [result, t] = await Promise.all([overviewP, getTranslations()]);
  if (!result.ok) {
    return (
      <SectionFrame
        id="ops-summary"
        title={t("ops.summary.title")}
        error={result.error}
      />
    );
  }
  const o = result.data;
  return (
    <div className="flex flex-col gap-3">
      {refresh && o.cached ? (
        <MessageBar intent="info">{t("health.refreshTooSoon")}</MessageBar>
      ) : null}
      <SectionFrame
        id="ops-summary"
        title={t("ops.summary.title")}
        description={t("ops.summary.tenantsIncluded", {
          count: o.tenantsIncluded,
        })}
        computedAt={o.computedAt}
        bare
      >
        <OpsSummary metrics={o.platform} />
      </SectionFrame>
    </div>
  );
}

async function OverviewDetail({
  overviewP,
}: {
  overviewP: Promise<OverviewResult>;
}) {
  const [result, t] = await Promise.all([overviewP, getTranslations()]);
  // The KPI section above already reports a failed overview.
  if (!result.ok) return null;
  const o = result.data;
  return (
    <div className="flex flex-col gap-5">
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,1.4fr)]">
        <SectionFrame
          id="ops-budget"
          title={t("ops.budget.sectionTitle")}
          computedAt={o.computedAt}
          bare
        >
          <BudgetCard budget={o.budget} />
        </SectionFrame>
        <SectionFrame
          id="ops-engines"
          title={t("ops.engines.title")}
          description={t("ops.engines.description")}
          bare
        >
          <EngineQuotaTable items={o.engines} />
        </SectionFrame>
      </div>
      <SectionFrame
        id="ops-eval"
        title={t("health.eval.title")}
        description={t("health.eval.description")}
        bare
      >
        {o.eval.latest ? (
          <EvalTile data={o.eval} variant="operator" />
        ) : (
          <div className="flex flex-col gap-1 rounded-lg border border-neutral-stroke2 bg-card px-4 py-3 sm:flex-row sm:items-center sm:justify-between sm:gap-4">
            <p className="text-dense text-neutral-fg3">
              {t("ops.evalEmpty.body")}
            </p>
            <Link href={OPS_EVAL_HREF} className={denseLink}>
              {t("ops.evalEmpty.link")}
              <ArrowRight
                aria-hidden
                strokeWidth={ICON_STROKE}
                className="size-4"
              />
            </Link>
          </div>
        )}
      </SectionFrame>
    </div>
  );
}

async function Tenants({
  tenantsP,
  view,
}: {
  tenantsP: Promise<ActionResult<OperatorTenantPage>>;
  view: OpsView;
}) {
  const [result, t] = await Promise.all([tenantsP, getTranslations("ops")]);
  return (
    <SectionFrame
      id="ops-tenants"
      title={t("tenants.title")}
      description={t("tenants.description")}
      computedAt={result.ok ? result.data.computedAt : null}
      error={result.ok ? null : result.error}
      actions={
        result.ok ? (
          <TenantSort
            sort={view.sort}
            view={{
              period: view.period,
              filters: view.filters,
              pageSize: view.pageSize,
            }}
          />
        ) : null
      }
      bare
    >
      {result.ok ? (
        <TenantTable
          data={result.data}
          sort={view.sort}
          view={{
            period: view.period,
            filters: view.filters,
            pageSize: view.pageSize,
          }}
        />
      ) : null}
    </SectionFrame>
  );
}
