import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { CalendarPlus, Settings } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PlannerCalendar } from "@/components/planner/planner-calendar";
import { ComingUp, PlansRail, type RailProduct } from "@/components/planner/planner-rail";
import { buttonVariants } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { listSkuClusters } from "@/lib/actions/library/skus.actions";
import { getPlannerCalendar } from "@/lib/actions/planner/get-calendar";
import { listPlans } from "@/lib/actions/planner/list-plans";
import { PLANNER_MOMENTS_HREF, PLANNER_SETTINGS_HREF } from "@/lib/planner/routes";
import { addMonths, isPlannable, monthOf, monthsBetween } from "@/lib/planner/format";
import { parseOccurrenceIds, plannerToday } from "@/lib/planner/page-data";
import { MONTH_PATTERN, type Occurrence, PLANNER_LIMITS } from "@/lib/types/planner";

/** How many moments the "Coming up" rail lists. */
const COMING_UP_COUNT = 5;

/** Plannable moments from today in date order, skipping the one the teal block already shows. */
function comingUp(occurrences: Occurrence[], today: string, skip: string | null): Occurrence[] {
  return occurrences
    .filter((o) => !!o.date && o.date >= today && isPlannable(o, today) && o.occurrenceId !== skip)
    .sort((a, b) => (a.date as string).localeCompare(b.date as string))
    .slice(0, COMING_UP_COUNT);
}

/** The teal block's moment: the nearest dated moment still ahead in the viewed calendar. */
function featuredId(occurrences: Occurrence[], today: string): string | null {
  const ahead = occurrences
    .filter((o) => o.dateStatus !== "unset" && !!o.date && (o.endDate ?? o.date) >= today)
    .sort((a, b) => (a.date as string).localeCompare(b.date as string));
  return ahead[0]?.occurrenceId ?? null;
}

export async function generateMetadata() {
  const t = await getTranslations("planner");
  return { title: t("title") };
}

/**
 * Rencana Promo (014 US1, T034; 017 look): moments timeline or month calendar
 * on the left; the rail holds the next moment, "Coming up" with a suggested
 * product and "Make it", then the seller's plans.
 */
export default async function PlannerPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const t = await getTranslations("planner");
  const { today, provinceSet } = await plannerToday();
  const currentMonth = monthOf(today);
  const view = params.view === "quarter" ? "quarter" : "month";
  const rawFrom = typeof params.from === "string" && MONTH_PATTERN.test(params.from) ? params.from : currentMonth;
  const ahead = monthsBetween(currentMonth, rawFrom);
  const fromMonth =
    ahead < 0 ? currentMonth : ahead > PLANNER_LIMITS.viewMonthsAhead ? addMonths(currentMonth, PLANNER_LIMITS.viewMonthsAhead) : rawFrom;

  const months = view === "quarter" ? 3 : 1;
  const sameRange = fromMonth === currentMonth && months === PLANNER_LIMITS.maxMonths;
  const [calendar, horizonResult, plans, skus] = await Promise.all([
    getPlannerCalendar(fromMonth, months),
    sameRange ? null : getPlannerCalendar(currentMonth, PLANNER_LIMITS.maxMonths),
    listPlans(),
    listSkuClusters(),
  ]);
  const horizon = horizonResult ?? calendar;

  const sortedPlans = plans.ok
    ? [...plans.data].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
    : [];
  const products: RailProduct[] = skus.ok
    ? skus.data
        .filter((sku) => !!sku.coverThumb)
        .map((sku) => ({ id: sku.id, name: sku.name, thumb: sku.coverThumb ?? null }))
    : [];
  const upcoming = horizon.ok
    ? comingUp(horizon.data.occurrences, today, calendar.ok ? featuredId(calendar.data.occurrences, today) : null)
    : [];

  const rail = (
    <>
      <ComingUp moments={upcoming} products={products} today={today} />
      <PlansRail plans={sortedPlans} loadError={!plans.ok} />
    </>
  );

  return (
    <PageContainer className="pb-24 md:pb-6">
      <PageHeader
        className="pt-3 md:pt-4"
        title={t("title")}
        description={t("description")}
        actions={
          <div className="flex flex-wrap gap-2">
            <Link href={PLANNER_MOMENTS_HREF} className={buttonVariants({ variant: "outline" })}>
              <CalendarPlus aria-hidden />
              {t("nav.moments")}
            </Link>
            <Link href={PLANNER_SETTINGS_HREF} className={buttonVariants({ variant: "outline" })}>
              <Settings aria-hidden />
              {t("nav.settings")}
            </Link>
          </div>
        }
      />

      {calendar.ok ? (
        <PlannerCalendar
          key={`${calendar.data.fromMonth}:${view}`}
          calendar={calendar.data}
          view={view}
          fromMonth={fromMonth}
          currentMonth={currentMonth}
          today={today}
          initialSelected={parseOccurrenceIds(params.occ)}
          provinceSet={provinceSet}
          rail={rail}
        />
      ) : (
        <div className="flex flex-col gap-6">
          <ErrorState title={t("calendar.loadError")} className="rounded-lg border border-neutral-stroke2 bg-card" />
          {rail}
        </div>
      )}
    </PageContainer>
  );
}
