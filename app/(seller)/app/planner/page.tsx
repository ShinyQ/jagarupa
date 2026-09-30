import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { CalendarPlus, ClipboardList, Settings } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PlannerCalendar } from "@/components/planner/planner-calendar";
import { PlansList } from "@/components/planner/plans-list";
import { buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { MessageBar } from "@/components/ui/message-bar";
import { getPlannerCalendar } from "@/lib/actions/planner/get-calendar";
import { listPlans } from "@/lib/actions/planner/list-plans";
import { PLANNER_MOMENTS_HREF, PLANNER_SETTINGS_HREF } from "@/lib/planner/routes";
import { addMonths, monthOf, monthsBetween } from "@/lib/planner/format";
import { parseOccurrenceIds, plannerToday } from "@/lib/planner/page-data";
import { MONTH_PATTERN, PLANNER_LIMITS } from "@/lib/types/planner";

export async function generateMetadata() {
  const t = await getTranslations("planner");
  return { title: t("title") };
}

/** Rencana Promo (014 US1, T034): moment calendar and the seller's plans. */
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

  const [calendar, plans] = await Promise.all([
    getPlannerCalendar(fromMonth, view === "quarter" ? 3 : 1),
    listPlans(),
  ]);

  const openPlans = plans.ok
    ? [...plans.data].sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
    : [];

  return (
    <PageContainer size="lg" className="pb-24 md:pb-6">
      <PageHeader
        className="pt-3 md:pt-4"
        title={t("title")}
        description={t("description")}
        actions={
          <div className="flex flex-wrap gap-2">
            <Link href={PLANNER_MOMENTS_HREF} className={buttonVariants({ variant: "outline", className: "min-h-11" })}>
              <CalendarPlus aria-hidden />
              {t("nav.moments")}
            </Link>
            <Link href={PLANNER_SETTINGS_HREF} className={buttonVariants({ variant: "outline", className: "min-h-11" })}>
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
        />
      ) : (
        <ErrorState title={t("calendar.loadError")} className="rounded-lg border border-neutral-stroke2 bg-card" />
      )}

      <section aria-labelledby="my-plans" className="mt-8 flex flex-col gap-2">
        <h2 id="my-plans" className="text-subtitle font-semibold text-neutral-fg1">
          {t("plans.heading")}
        </h2>
        {!plans.ok ? (
          <MessageBar intent="error">{t("plans.loadError")}</MessageBar>
        ) : openPlans.length === 0 ? (
          <EmptyState
            size="sm"
            icon={ClipboardList}
            title={t("plans.empty")}
            description={t("plans.emptyBody")}
            className="rounded-lg border border-neutral-stroke2 bg-card"
          />
        ) : (
          <PlansList plans={openPlans} />
        )}
      </section>
    </PageContainer>
  );
}
