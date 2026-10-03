import { Suspense } from "react";

import { getTranslations } from "next-intl/server";
import Link from "next/link";
import { notFound } from "next/navigation";

import { ArrowLeft } from "lucide-react";

import { BrandTabs } from "@/components/brand/brand-tabs";
import { FilterBar } from "@/components/health/filter-bar";
import { LazyOccurrenceTable } from "@/components/health/lazy";
import { RuleTitle } from "@/components/health/rule-heading";
import {
  SectionFrame,
  SectionSkeleton,
} from "@/components/health/section-frame";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import type { ActionResult } from "@/lib/actions/action-result";
import { getHealthOptions } from "@/lib/actions/health/get-options";
import { listHealthRuleOccurrences } from "@/lib/actions/health/list-occurrences";
import {
  type HealthView,
  healthViewHref,
  parseHealthSearchParams,
  type RawSearchParams,
} from "@/lib/health/query-params";
import { HEALTH_HREF } from "@/lib/nav/health-menu";
import {
  HEALTH_RULE_ID_PATTERN,
  type HealthFilterOptions,
  type OccurrencePage,
} from "@/lib/types/health";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("health.occurrences");
  return { title: t("title") };
}

/**
 * Occurrences of one rule for the active tenant (013 US2, FR-020): the same
 * filters as the dashboard, 20 per page, with links to the run, the composed
 * asset and the audit record.
 */
export default async function RuleOccurrencesPage({
  params,
  searchParams,
}: {
  params: Promise<{ ruleId: string }>;
  searchParams: Promise<RawSearchParams>;
}) {
  const [{ ruleId: rawRuleId }, sp] = await Promise.all([params, searchParams]);
  const ruleId = decodeURIComponent(rawRuleId);
  if (!HEALTH_RULE_ID_PATTERN.test(ruleId)) notFound();

  const view = parseHealthSearchParams(sp);
  const t = await getTranslations("health.occurrences");
  const optionsP = getHealthOptions();
  const occurrencesP = listHealthRuleOccurrences(
    ruleId,
    view.filters,
    view.page,
    view.pageSize,
  );
  const back = healthViewHref(HEALTH_HREF, {
    period: view.period,
    filters: view.filters,
  });

  return (
    <PageContainer size="xl">
      <div className="pt-3">
        <Link
          href={back}
          className="-ml-2 inline-flex min-h-11 items-center gap-1.5 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover"
        >
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
          {t("back")}
        </Link>
      </div>
      <PageHeader
        title={<RuleTitle ruleId={ruleId} />}
        description={t("intro", { ruleId })}
        className="pt-1 md:pt-1"
      />
      <BrandTabs />
      <div className="mt-4 flex flex-col gap-6 md:mt-5">
        <Suspense fallback={<SectionSkeleton height={44} />}>
          <RuleFilters ruleId={ruleId} view={view} optionsP={optionsP} />
        </Suspense>
        <Suspense fallback={<SectionSkeleton title={t("title")} height={320} />}>
          <Occurrences
            ruleId={ruleId}
            view={view}
            occurrencesP={occurrencesP}
            optionsP={optionsP}
          />
        </Suspense>
      </div>
    </PageContainer>
  );
}

async function RuleFilters({
  ruleId,
  view,
  optionsP,
}: {
  ruleId: string;
  view: HealthView;
  optionsP: Promise<ActionResult<HealthFilterOptions>>;
}) {
  const options = await optionsP;
  return (
    <FilterBar
      key={`${view.period}-${view.filters.from}-${view.filters.to}`}
      pathname={`${HEALTH_HREF}/rules/${encodeURIComponent(ruleId)}`}
      period={view.period}
      filters={view.filters}
      brands={options.ok ? options.data.brands : []}
      channels={options.ok ? options.data.channels : []}
      engines={options.ok ? options.data.engines : []}
    />
  );
}

async function Occurrences({
  ruleId,
  view,
  occurrencesP,
  optionsP,
}: {
  ruleId: string;
  view: HealthView;
  occurrencesP: Promise<ActionResult<OccurrencePage>>;
  optionsP: Promise<ActionResult<HealthFilterOptions>>;
}) {
  const [result, options, t] = await Promise.all([
    occurrencesP,
    optionsP,
    getTranslations("health.occurrences"),
  ]);
  return (
    <SectionFrame
      id="occurrences"
      title={t("title")}
      computedAt={result.ok ? result.data.computedAt : null}
      error={result.ok ? null : result.error}
      bare
    >
      {result.ok ? (
        <LazyOccurrenceTable
          ruleId={ruleId}
          data={result.data}
          view={{
            period: view.period,
            filters: view.filters,
            pageSize: view.pageSize,
          }}
          channels={options.ok ? options.data.channels : []}
          engines={options.ok ? options.data.engines : []}
        />
      ) : null}
    </SectionFrame>
  );
}
