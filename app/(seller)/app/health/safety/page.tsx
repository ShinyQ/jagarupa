import { Suspense } from "react";

import Link from "next/link";

import { ArrowLeft } from "lucide-react";
import { getTranslations } from "next-intl/server";

import { BrandTabs } from "@/components/brand/brand-tabs";
import { FilterBar } from "@/components/health/filter-bar";
import { LazySafetyEventsTable } from "@/components/health/lazy";
import {
  SectionFrame,
  SectionSkeleton,
} from "@/components/health/section-frame";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import type { ActionResult } from "@/lib/actions/action-result";
import { getHealthOptions } from "@/lib/actions/health/get-options";
import { listHealthSafetyEvents } from "@/lib/actions/health/list-safety-events";
import {
  type HealthView,
  healthViewHref,
  parseHealthSearchParams,
  parseSafetyEventSearchParams,
  type RawSearchParams,
  safetyEventsHref,
} from "@/lib/health/query-params";
import { HEALTH_HREF, HEALTH_SAFETY_HREF } from "@/lib/nav/health-menu";
import type {
  HealthFilterOptions,
  SafetyEventFilters,
  SafetyEventPage,
} from "@/lib/types/health";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("health.safety.events");
  return { title: t("title") };
}

/**
 * Safety events of the active tenant (013 FR-018): the same filters as the
 * dashboard plus an optional source or severity, 20 per page, each row
 * opening the run in the Studio.
 */
export default async function SafetyEventsPage({
  searchParams,
}: {
  searchParams: Promise<RawSearchParams>;
}) {
  const sp = await searchParams;
  const view = parseHealthSearchParams(sp);
  const safety = parseSafetyEventSearchParams(sp);
  const t = await getTranslations("health.safety");
  const optionsP = getHealthOptions();
  const eventsP = listHealthSafetyEvents(
    view.filters,
    safety,
    view.page,
    view.pageSize,
  );
  const back = healthViewHref(HEALTH_HREF, {
    period: view.period,
    filters: view.filters,
  });
  const severityLabel = safety.severity
    ? /^\d+$/.test(safety.severity)
      ? t("severityLevel", { level: safety.severity })
      : t.has(`severity.${safety.severity}`)
        ? t(`severity.${safety.severity}`)
        : safety.severity
    : null;
  const scope = [
    safety.source ? t(`source.${safety.source}`) : null,
    severityLabel,
  ].filter(Boolean);

  return (
    <PageContainer size="xl">
      <div className="pt-3">
        <Link
          href={back}
          className="-ml-2 inline-flex min-h-11 items-center gap-1.5 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover"
        >
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
          {t("events.back")}
        </Link>
      </div>
      <PageHeader
        title={t("events.title")}
        description={
          scope.length > 0
            ? t("events.introScoped", { scope: scope.join(", ") })
            : t("events.intro")
        }
        className="pt-1 md:pt-1"
      />
      <BrandTabs />
      <div className="mt-4 flex flex-col gap-6 md:mt-5">
        <Suspense fallback={<SectionSkeleton height={44} />}>
          <SafetyFilters view={view} safety={safety} optionsP={optionsP} />
        </Suspense>
        {scope.length > 0 ? (
          <Link
            href={safetyEventsHref(
              HEALTH_SAFETY_HREF,
              { period: view.period, filters: view.filters },
              {},
            )}
            className="-mt-3 inline-flex min-h-11 w-fit items-center rounded-sm text-body text-brand-foreground outline-hidden focus-ring hover:underline"
          >
            {t("events.showAll")}
          </Link>
        ) : null}
        <Suspense
          fallback={<SectionSkeleton title={t("events.title")} height={320} />}
        >
          <Events view={view} safety={safety} eventsP={eventsP} />
        </Suspense>
      </div>
    </PageContainer>
  );
}

function safetyQuery(safety: SafetyEventFilters): string {
  const out = new URLSearchParams();
  if (safety.source) out.set("source", safety.source);
  if (safety.severity) out.set("severity", safety.severity);
  return out.toString();
}

async function SafetyFilters({
  view,
  safety,
  optionsP,
}: {
  view: HealthView;
  safety: SafetyEventFilters;
  optionsP: Promise<ActionResult<HealthFilterOptions>>;
}) {
  const options = await optionsP;
  return (
    <FilterBar
      key={`${view.period}-${view.filters.from}-${view.filters.to}`}
      pathname={HEALTH_SAFETY_HREF}
      extraQuery={safetyQuery(safety)}
      period={view.period}
      filters={view.filters}
      brands={options.ok ? options.data.brands : []}
      channels={options.ok ? options.data.channels : []}
      engines={options.ok ? options.data.engines : []}
    />
  );
}

async function Events({
  view,
  safety,
  eventsP,
}: {
  view: HealthView;
  safety: SafetyEventFilters;
  eventsP: Promise<ActionResult<SafetyEventPage>>;
}) {
  const [result, t] = await Promise.all([
    eventsP,
    getTranslations("health.safety.events"),
  ]);
  return (
    <SectionFrame
      id="safety-events"
      title={t("title")}
      computedAt={result.ok ? result.data.computedAt : null}
      error={result.ok ? null : result.error}
      bare
    >
      {result.ok ? (
        <LazySafetyEventsTable
          data={result.data}
          view={{
            period: view.period,
            filters: view.filters,
            pageSize: view.pageSize,
          }}
          safety={safety}
        />
      ) : null}
    </SectionFrame>
  );
}
