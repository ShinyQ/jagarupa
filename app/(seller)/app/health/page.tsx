import { Suspense } from "react";

import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { Activity } from "lucide-react";

import { BrandTabs } from "@/components/brand/brand-tabs";
import { CostSection } from "@/components/health/cost-section";
import { EngineTable } from "@/components/health/engine-table";
import { EvalTile } from "@/components/health/eval-tile";
import { FidelityCard } from "@/components/health/fidelity-card";
import { FilterBar } from "@/components/health/filter-bar";
import { LatencyCard } from "@/components/health/latency-card";
import { LazyExportMenu, LazyRulesTable } from "@/components/health/lazy";
import { MetricDefinitionsSheet } from "@/components/health/metric-definitions-sheet";
import { QualityTrends } from "@/components/health/quality-trends";
import { RefreshButton } from "@/components/health/refresh-button";
import { RefusalsCard } from "@/components/health/refusals-card";
import { SafetyCard } from "@/components/health/safety-card";
import {
  SectionFrame,
  SectionSkeleton,
} from "@/components/health/section-frame";
import { SlopBands } from "@/components/health/slop-bands";
import { SummaryRow } from "@/components/health/summary-row";
import { ValueTile } from "@/components/health/value-tile";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionResult } from "@/lib/actions/action-result";
import { getHealthEngines } from "@/lib/actions/health/get-engines";
import { getHealthEval } from "@/lib/actions/health/get-eval";
import { getHealthOptions } from "@/lib/actions/health/get-options";
import { getTenantHealth } from "@/lib/actions/health/get-tenant-health";
import { listHealthRules } from "@/lib/actions/health/list-rules";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { periodLine, serverOptionLabel } from "@/lib/health/labels.server";
import {
  type HealthView,
  parseHealthSearchParams,
  type RawSearchParams,
} from "@/lib/health/query-params";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { HEALTH_HREF } from "@/lib/nav/health-menu";
import { STUDIO_HREF } from "@/lib/nav/seller-menu";
import type {
  EngineBreakdown,
  EvalTile as EvalTileData,
  HealthFilterOptions,
  RulePage,
  TenantHealthSnapshot,
} from "@/lib/types/health";

export async function generateMetadata() {
  const t = await getTranslations("health");
  return { title: t("title") };
}

type OptionsResult = ActionResult<HealthFilterOptions>;

/**
 * Seller brand health dashboard (013 US1, US2, US4, US6, US8). Filters live
 * in the page address (Next 16 async searchParams); every section streams in
 * its own Suspense boundary and fails on its own (FR-054). Single column on
 * the phone, multi-column from md up.
 */
export default async function BrandHealthPage({
  searchParams,
}: {
  searchParams: Promise<RawSearchParams>;
}) {
  const view = parseHealthSearchParams(await searchParams);
  const t = await getTranslations("health");
  const { filters } = view;

  const optionsP = getHealthOptions();
  const snapshotP = getTenantHealth(filters, { refresh: view.refresh });
  const enginesP = getHealthEngines(filters);
  const rulesP = listHealthRules(filters, view.page, view.pageSize);
  const evalP = getHealthEval();

  return (
    <PageContainer>
      <PageHeader
        title={t("title")}
        description={t("intro")}
        actions={
          <>
            <RefreshButton />
            <Suspense fallback={null}>
              <ExportControl view={view} optionsP={optionsP} />
            </Suspense>
          </>
        }
      />
      <BrandTabs />
      <div className="mt-4 flex flex-col gap-6 md:mt-5 md:gap-8">
        <Suspense fallback={<SectionSkeleton height={44} />}>
          <Filters view={view} optionsP={optionsP} />
        </Suspense>
        <Suspense fallback={<SnapshotSkeleton />}>
          <SnapshotSections
            snapshotP={snapshotP}
            refresh={view.refresh}
            view={view}
          />
        </Suspense>
        <Suspense fallback={<SectionSkeleton title={t("engines.title")} />}>
          <EnginesSection enginesP={enginesP} optionsP={optionsP} />
        </Suspense>
        <Suspense
          fallback={<SectionSkeleton title={t("rules.title")} height={280} />}
        >
          <RulesSection rulesP={rulesP} view={view} />
        </Suspense>
        <Suspense
          fallback={<SectionSkeleton title={t("eval.title")} height={240} />}
        >
          <EvalSection evalP={evalP} />
        </Suspense>
      </div>
    </PageContainer>
  );
}

async function ExportControl({
  view,
  optionsP,
}: {
  view: HealthView;
  optionsP: Promise<OptionsResult>;
}) {
  const [t, rawLocale, ctx, options] = await Promise.all([
    getTranslations(),
    getLocale(),
    getTenantContext(),
    optionsP,
  ]);
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const opts = options.ok ? options.data : undefined;
  const { filters } = view;
  const lines = [
    t("health.export.tenant", {
      name: ctx.ok ? ctx.data.tenant.displayName : "-",
    }),
    periodLine(t, filters.from, filters.to, locale),
    t("health.export.filters", {
      brand: filters.brandId
        ? serverOptionLabel(t, opts?.brands, filters.brandId)
        : t("health.filters.allBrands"),
      channel: filters.channelId
        ? serverOptionLabel(t, opts?.channels, filters.channelId)
        : t("health.filters.allChannels"),
      engine: filters.engineId
        ? serverOptionLabel(t, opts?.engines, filters.engineId)
        : t("health.filters.allEngines"),
    }),
  ];
  return <LazyExportMenu scope="tenant" filters={filters} headerLines={lines} />;
}

async function Filters({
  view,
  optionsP,
}: {
  view: HealthView;
  optionsP: Promise<OptionsResult>;
}) {
  const options = await optionsP;
  const t = await getTranslations("health");
  return (
    <div className="flex flex-col gap-1">
      <FilterBar
        key={`${view.period}-${view.filters.from}-${view.filters.to}`}
        pathname={HEALTH_HREF}
        period={view.period}
        filters={view.filters}
        brands={options.ok ? options.data.brands : []}
        channels={options.ok ? options.data.channels : []}
        engines={options.ok ? options.data.engines : []}
      />
      {options.ok ? null : (
        <p className="text-caption text-neutral-fg3">{t("filters.optionsError")}</p>
      )}
    </div>
  );
}

function isEmptySnapshot(snapshot: TenantHealthSnapshot): boolean {
  const runs = snapshot.summary.find((m) => m.metricId === "runs");
  return (runs?.value ?? 0) === 0 && snapshot.refusals.count === 0;
}

async function SnapshotSections({
  snapshotP,
  refresh,
  view,
}: {
  snapshotP: Promise<ActionResult<TenantHealthSnapshot>>;
  refresh: boolean;
  view: HealthView;
}) {
  const [result, t] = await Promise.all([snapshotP, getTranslations("health")]);
  if (!result.ok) {
    return (
      <SectionFrame id="summary" title={t("summary.title")} error={result.error} />
    );
  }
  const s = result.data;
  const at = s.computedAt;

  return (
    <div className="flex flex-col gap-6 md:gap-8">
      {refresh && s.cached ? (
        <MessageBar intent="info">{t("refreshTooSoon")}</MessageBar>
      ) : null}
      {s.truncated ? (
        <MessageBar intent="warning">{t("truncated")}</MessageBar>
      ) : null}
      {isEmptySnapshot(s) ? (
        <EmptyState
          icon={Activity}
          title={t("empty.title")}
          description={t("empty.body")}
          className="rounded-lg border border-neutral-stroke2 bg-card py-12"
          action={
            <Button asChild variant="primary" size="lg">
              <Link href={STUDIO_HREF}>{t("empty.action")}</Link>
            </Button>
          }
        />
      ) : (
        <>
          <SectionFrame id="summary" title={t("summary.title")} computedAt={at} bare>
            <SummaryRow metrics={s.summary} heroMetric="rubric" series={s.series} />
          </SectionFrame>
          <SectionFrame
            id="trends"
            title={t("trends.title")}
            description={t("trends.description")}
            computedAt={at}
          >
            <QualityTrends series={s.series} />
          </SectionFrame>
          <div className="grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
            <SectionFrame
              id="slop-bands"
              title={t("slopBands.title")}
              description={t("slopBands.description")}
              computedAt={at}
            >
              <SlopBands bands={s.slopBands} />
            </SectionFrame>
            <SectionFrame id="value" title={t("value.sectionTitle")} computedAt={at} bare>
              <ValueTile value={s.value} />
            </SectionFrame>
          </div>
          <SectionFrame id="signals" title={t("signals.title")} computedAt={at} bare>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <FidelityCard fidelity={s.fidelity} />
              <RefusalsCard refusals={s.refusals} />
              <SafetyCard
                safety={s.safety}
                view={{ period: view.period, filters: view.filters }}
              />
              <LatencyCard latency={s.latency} />
            </div>
          </SectionFrame>
          <SectionFrame id="cost" title={t("cost.title")} computedAt={at} bare>
            <CostSection cost={s.cost} credits={s.credits} />
          </SectionFrame>
        </>
      )}
      <MetricDefinitionsSheet
        definitionsVersion={s.definitionsVersion}
        valueModelVersion={s.value.modelVersion}
      />
    </div>
  );
}

async function SnapshotSkeleton() {
  const t = await getTranslations("health");
  return (
    <div className="flex flex-col gap-6 md:gap-8">
      <SectionSkeleton title={t("summary.title")} height={240} />
      <SectionSkeleton title={t("trends.title")} height={260} />
    </div>
  );
}

async function EnginesSection({
  enginesP,
  optionsP,
}: {
  enginesP: Promise<ActionResult<EngineBreakdown>>;
  optionsP: Promise<OptionsResult>;
}) {
  const [result, options, t] = await Promise.all([
    enginesP,
    optionsP,
    getTranslations("health"),
  ]);
  return (
    <SectionFrame
      id="engines"
      title={t("engines.title")}
      description={t("engines.description")}
      computedAt={result.ok ? result.data.computedAt : null}
      error={result.ok ? null : result.error}
      bare
    >
      {result.ok ? (
        <EngineTable
          items={result.data.items}
          engines={options.ok ? options.data.engines : []}
        />
      ) : null}
    </SectionFrame>
  );
}

async function RulesSection({
  rulesP,
  view,
}: {
  rulesP: Promise<ActionResult<RulePage>>;
  view: HealthView;
}) {
  const [result, t] = await Promise.all([rulesP, getTranslations("health")]);
  return (
    <SectionFrame
      id="rules"
      title={t("rules.title")}
      description={t("rules.description")}
      computedAt={result.ok ? result.data.computedAt : null}
      error={result.ok ? null : result.error}
      bare
    >
      {result.ok ? (
        <LazyRulesTable
          data={result.data}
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

async function EvalSection({
  evalP,
}: {
  evalP: Promise<ActionResult<EvalTileData>>;
}) {
  const [result, t] = await Promise.all([evalP, getTranslations("health")]);
  return (
    <SectionFrame
      id="eval"
      title={t("eval.title")}
      description={t("eval.description")}
      error={result.ok ? null : result.error}
      bare
    >
      {result.ok ? <EvalTile data={result.data} /> : null}
    </SectionFrame>
  );
}
