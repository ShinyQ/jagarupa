import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft, Palette } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { PlanWizard } from "@/components/planner/plan-wizard";
import { buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { getPlannerCalendar } from "@/lib/actions/planner/get-calendar";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { PLANNER_HREF } from "@/lib/nav/seller-menu";
import { addMonths, monthOf, monthsBetween, occurrenceIdDate } from "@/lib/planner/format";
import { parseOccurrenceIds, plannerCatalog, plannerToday } from "@/lib/planner/page-data";
import { MONTH_PATTERN, PLANNER_LIMITS } from "@/lib/types/planner";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** Demo plans are capped by the api (DEMO_PLAN_LIMIT, research R15). */
const DEMO_MAX_ITEMS = 3;

export async function generateMetadata() {
  const t = await getTranslations("planner.wizard");
  return { title: t("title") };
}

/** Plan wizard (014 US2, T044): at most 6 steps from the calendar to a confirmed plan. */
export default async function NewPlanPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const t = await getTranslations("planner");
  const selected = parseOccurrenceIds(params.occ);
  const { today } = await plannerToday();
  const currentMonth = monthOf(today);
  const firstSelected = selected
    .map(occurrenceIdDate)
    .filter((d): d is string => !!d)
    .sort()[0];
  const rawFrom =
    typeof params.from === "string" && MONTH_PATTERN.test(params.from)
      ? params.from
      : firstSelected
        ? monthOf(firstSelected)
        : currentMonth;
  const ahead = monthsBetween(currentMonth, rawFrom);
  const fromMonth =
    ahead < 0 ? currentMonth : ahead > PLANNER_LIMITS.viewMonthsAhead ? addMonths(currentMonth, PLANNER_LIMITS.viewMonthsAhead) : rawFrom;

  const [calendar, catalog, ctx] = await Promise.all([
    getPlannerCalendar(fromMonth, 3),
    plannerCatalog(),
    getTenantContext(),
  ]);
  const demo = ctx.ok ? ctx.data.demo : false;
  const canEdit = ctx.ok ? ctx.data.permissions.includes("runs.start") : false;

  const header = (
    <>
      <div className="pt-3">
        <Link
          href={PLANNER_HREF}
          className="-ml-2 inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-body text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
          {t("title")}
        </Link>
      </div>
      <PageHeader title={t("wizard.title")} description={t("wizard.description")} className="pt-1 md:pt-1" />
    </>
  );

  if (!calendar.ok || !catalog.options.ok) {
    return (
      <PageContainer size="md">
        {header}
        <ErrorState title={t("wizard.loadError")} className="rounded-lg border border-neutral-stroke2 bg-card" />
      </PageContainer>
    );
  }

  if (!catalog.options.data.brandReady) {
    return (
      <PageContainer size="md">
        {header}
        <EmptyState
          icon={Palette}
          title={t("wizard.brandNotReady")}
          description={t("wizard.brandNotReadyBody")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
          action={
            <Link href="/app/brand" className={buttonVariants({ className: "min-h-11" })}>
              {t("wizard.toBrand")}
            </Link>
          }
        />
      </PageContainer>
    );
  }

  return (
    <PageContainer size="md" className="pb-24 md:pb-6">
      {header}
      <PlanWizard
        occurrences={calendar.data.occurrences}
        initialSelected={selected}
        today={today}
        products={catalog.products}
        thumbs={catalog.thumbs}
        channels={catalog.channels}
        presets={catalog.presets}
        maxItems={demo ? DEMO_MAX_ITEMS : PLANNER_LIMITS.maxItemsPerPlan}
        canEdit={canEdit}
        engineCatalog={catalog.engineCatalog}
      />
    </PageContainer>
  );
}
