"use client";

import { type ReactNode, useState } from "react";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { CalendarX2, ChevronLeft, ChevronRight, MapPin } from "lucide-react";

import { PageGrid, PageGridAside, PageGridMain } from "@/components/layout/page-grid";
import { buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { MessageBar } from "@/components/ui/message-bar";
import { PLANNER_HREF } from "@/lib/nav/seller-menu";
import { PLANNER_MOMENTS_HREF, PLANNER_NEW_HREF, PLANNER_SETTINGS_HREF } from "@/lib/planner/routes";
import {
  addMonths,
  formatMonth,
  horizonEnd,
  isPlannable,
  monthOf,
  monthsBetween,
  occurrenceIdDate,
  periodFor,
} from "@/lib/planner/format";
import { type CalendarView, type Occurrence, PLANNER_LIMITS } from "@/lib/types/planner";
import { cn } from "@/lib/utils";

import { ActionBar } from "./action-bar";
import { MomentCard, MomentTimeline, nextMomentOf } from "./moment-timeline";
import { MonthGrid } from "./month-grid";
import { PeriodToggle, type PeriodView } from "./period-toggle";
import { usePlannerText } from "./use-planner-text";

// The moment sheet loads on first open to keep the seller first-load JS budget (FR-032).
const OccurrenceSheet = dynamic(() => import("./occurrence-sheet").then((m) => m.OccurrenceSheet));

/**
 * Calendar of selling moments (US1, T033, T034): month by default, quarter
 * toggle, up to 12 months ahead; pick moments, then "Buat rencana". From lg
 * it is the 8 column side of an 8-4 grid; the 4 column rail starts with the
 * teal next-moment block, then the server-rendered `rail` (coming up, plans).
 */
export function PlannerCalendar({
  calendar,
  view,
  fromMonth,
  currentMonth,
  today,
  initialSelected,
  provinceSet,
  rail,
}: {
  calendar: CalendarView;
  view: PeriodView;
  fromMonth: string;
  currentMonth: string;
  today: string;
  initialSelected: string[];
  provinceSet: boolean;
  rail?: ReactNode;
}) {
  const { t, locale } = usePlannerText();
  const router = useRouter();
  const [selected, setSelected] = useState<Set<string>>(() => new Set(initialSelected));
  const [sheet, setSheet] = useState<Occurrence[] | null>(null);

  const months = view === "quarter" ? 3 : 1;
  const step = months;
  const lastFrom = addMonths(currentMonth, PLANNER_LIMITS.viewMonthsAhead);
  const prev = monthsBetween(currentMonth, fromMonth) > 0 ? addMonths(fromMonth, -step) : null;
  const next = monthsBetween(fromMonth, lastFrom) > 0 ? addMonths(fromMonth, step) : null;
  const clamp = (month: string) =>
    monthsBetween(currentMonth, month) < 0 ? currentMonth : monthsBetween(month, lastFrom) < 0 ? lastFrom : month;

  function href(from: string, nextView: PeriodView = view, occ: Iterable<string> = selected) {
    const query = new URLSearchParams({ from: clamp(from), view: nextView });
    const ids = [...occ];
    if (ids.length > 0) query.set("occ", ids.join(","));
    return `${PLANNER_HREF}?${query.toString()}`;
  }

  const plannable = (occurrence: Occurrence) => isPlannable(occurrence, today);

  function toggle(occurrence: Occurrence) {
    if (!plannable(occurrence)) return;
    setSelected((current) => {
      const nextSet = new Set(current);
      if (nextSet.has(occurrence.occurrenceId)) nextSet.delete(occurrence.occurrenceId);
      else nextSet.add(occurrence.occurrenceId);
      return nextSet;
    });
  }

  const monthList = Array.from({ length: months }, (_, i) => addMonths(calendar.fromMonth, i));
  const byMonth = new Map<string, Occurrence[]>(monthList.map((month) => [month, []]));
  for (const occurrence of calendar.occurrences) {
    const key = occurrence.date ? monthOf(occurrence.date) : monthList[0];
    (byMonth.get(key) ?? byMonth.get(monthList[0]))?.push(occurrence);
  }

  const upcoming = nextMomentOf(calendar.occurrences, today);

  const dates = [...selected].map(occurrenceIdDate).filter((d): d is string => !!d);
  const period = periodFor(dates, currentMonth);
  const newHref =
    period && selected.size > 0
      ? `${PLANNER_NEW_HREF}?occ=${encodeURIComponent([...selected].join(","))}&from=${period.startMonth}`
      : null;

  return (
    <div className="flex flex-col gap-4">
      <PageGrid variant="8-4">
        <PageGridMain className="gap-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <PeriodToggle value={view} onChange={(nextView) => router.push(href(fromMonth, nextView))} />
            <div className="flex items-center gap-1">
              <Link
                aria-label={t("calendar.prev")}
                aria-disabled={!prev}
                tabIndex={prev ? undefined : -1}
                href={prev ? href(prev) : "#"}
                className={cn(
                  buttonVariants({ variant: "subtle", size: "icon-lg" }),
                  "size-11",
                  !prev && "pointer-events-none text-neutral-fg3/60",
                )}
              >
                <ChevronLeft aria-hidden />
              </Link>
              <p
                className={cn("min-w-36 text-center text-neutral-fg1", months === 1 ? "text-title3" : "text-subtitle font-semibold")}
                aria-live="polite"
              >
                {months === 1
                  ? formatMonth(calendar.fromMonth, locale)
                  : `${formatMonth(monthList[0], locale)} ${t("common.until")} ${formatMonth(monthList[2], locale)}`}
              </p>
              <Link
                aria-label={t("calendar.next")}
                aria-disabled={!next}
                tabIndex={next ? undefined : -1}
                href={next ? href(next) : "#"}
                className={cn(
                  buttonVariants({ variant: "subtle", size: "icon-lg" }),
                  "size-11",
                  !next && "pointer-events-none text-neutral-fg3/60",
                )}
              >
                <ChevronRight aria-hidden />
              </Link>
            </div>
          </div>

          {monthsBetween(horizonEnd(today), monthList[monthList.length - 1]) > 0 ? (
            <MessageBar intent="info">
              {t("calendar.beyondHorizon", {
                max: PLANNER_LIMITS.maxMonths,
                month: formatMonth(horizonEnd(today), locale),
              })}
            </MessageBar>
          ) : null}

          {!provinceSet ? (
            <MessageBar intent="info" icon={<MapPin />}>
              {t("calendar.provinceHint")}{" "}
              <Link
                href={PLANNER_SETTINGS_HREF}
                className="rounded-sm font-semibold text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
              >
                {t("nav.settings")}
              </Link>
            </MessageBar>
          ) : null}

          {monthList.map((month) => {
            const list = byMonth.get(month) ?? [];
            return (
              <section key={month} aria-label={formatMonth(month, locale)} className="flex flex-col gap-3">
                {months > 1 ? (
                  <h2 className="text-title3 text-neutral-fg1">{formatMonth(month, locale)}</h2>
                ) : null}
                {list.length === 0 ? (
                  <EmptyState
                    size="sm"
                    icon={CalendarX2}
                    title={t("calendar.empty")}
                    description={t("calendar.emptyBody")}
                    className="rounded-lg border border-neutral-stroke2 bg-card"
                    action={
                      <Link href={PLANNER_MOMENTS_HREF} className={buttonVariants({ variant: "outline" })}>
                        {t("calendar.addCustom")}
                      </Link>
                    }
                  />
                ) : (
                  <>
                    <div className="md:hidden">
                      <MomentTimeline
                        occurrences={list}
                        today={today}
                        locale={locale}
                        nextId={upcoming?.occurrenceId ?? null}
                        selected={selected}
                        plannable={plannable}
                        onOpen={setSheet}
                        onToggle={toggle}
                        label={formatMonth(month, locale)}
                      />
                    </div>
                    <div className="hidden md:block">
                      <MonthGrid
                        month={month}
                        occurrences={list}
                        today={today}
                        locale={locale}
                        selected={selected}
                        plannable={plannable}
                        onOpen={setSheet}
                      />
                    </div>
                  </>
                )}
              </section>
            );
          })}
          <ul className="hidden flex-wrap items-center gap-x-5 gap-y-2 text-caption text-neutral-fg2 md:flex">
            <li className="inline-flex items-center gap-2">
              <span aria-hidden className="h-3 w-5 rounded-full border border-tone-teal-accent/40 bg-tone-teal-bg" />
              {t("calendar.legendCalendar")}
            </li>
            <li className="inline-flex items-center gap-2">
              <span aria-hidden className="h-3 w-5 rounded-full border border-primary/40 bg-brand-subtle" />
              {t("nav.moments")}
            </li>
            <li className="inline-flex items-center gap-2">
              <span aria-hidden className="h-3 w-5 rounded-full bg-primary" />
              {t("calendar.selected")}
            </li>
            <li className="inline-flex items-center gap-2">
              <span aria-hidden className="size-2 rounded-full bg-primary" />
              {t("calendar.covered")}
            </li>
          </ul>
        </PageGridMain>
        <PageGridAside>
          {upcoming ? (
            <section aria-label={t("calendar.nextMoment")} className="hidden md:block">
              <MomentCard
                occurrence={upcoming}
                today={today}
                locale={locale}
                featured
                selected={selected.has(upcoming.occurrenceId)}
                plannable={plannable(upcoming)}
                onOpen={(o) => setSheet([o])}
                onToggle={toggle}
              />
            </section>
          ) : null}
          {rail}
        </PageGridAside>
      </PageGrid>

      {selected.size > 0 ? (
        <ActionBar>
          <div className="min-w-0 flex-1" role="status" aria-live="polite">
            <p className="text-body font-semibold text-neutral-fg1">
              {t("calendar.selectedCount", { count: selected.size })}
            </p>
            {!period ? (
              <p className="text-caption text-status-warning-fg">
                {t("calendar.spanTooLong", { max: PLANNER_LIMITS.maxMonths })}
              </p>
            ) : (
              <p className="text-caption text-neutral-fg3">{t("calendar.selectedHint")}</p>
            )}
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setSelected(new Set())}
              className={buttonVariants({ variant: "secondary", size: "lg" })}
            >
              {t("calendar.clear")}
            </button>
            {newHref ? (
              <Link href={newHref} className={buttonVariants({ size: "lg", className: "flex-1 sm:min-w-40 sm:flex-none" })}>
                {t("calendar.createPlan")}
              </Link>
            ) : (
              <span
                aria-disabled
                className={buttonVariants({ size: "lg", className: "flex-1 opacity-60 sm:min-w-40 sm:flex-none" })}
              >
                {t("calendar.createPlan")}
              </span>
            )}
          </div>
        </ActionBar>
      ) : null}

      {sheet ? (
        <OccurrenceSheet
          occurrences={sheet}
          open
          onOpenChange={(open) => {
            if (!open) setSheet(null);
          }}
          today={today}
          selected={selected}
          onToggle={toggle}
        />
      ) : null}
    </div>
  );
}
