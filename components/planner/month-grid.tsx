"use client";

import { useTranslations } from "next-intl";

import { monthGridDays, parseIsoDate, weekdayNames } from "@/lib/planner/format";
import type { AppLocale } from "@/lib/i18n/locale";
import type { Occurrence } from "@/lib/types/planner";
import { cn } from "@/lib/utils";

import { MomentChip } from "./moment-chip";

const VISIBLE_PER_DAY = 3;

/** Occurrences shown on a day: their start date, or day 1 when they began last month. */
export function occurrencesByDay(month: string, occurrences: Occurrence[]): Map<string, Occurrence[]> {
  const days = new Map<string, Occurrence[]>();
  const first = `${month}-01`;
  for (const occurrence of occurrences) {
    if (!occurrence.date) continue;
    let day = occurrence.date;
    if (day < first && (occurrence.endDate ?? day) >= first) day = first;
    if (!day.startsWith(month)) continue;
    days.set(day, [...(days.get(day) ?? []), occurrence]);
  }
  return days;
}

/**
 * Month grid from 768 px (research R16): 7 columns, Monday first, up to three
 * color-blocked moment pills per day and a "+n" button that opens the rest in
 * the sheet. Today keeps its dark marker.
 * Moments already in a plan carry a clay dot (legend under the grid).
 */
export function MonthGrid({
  month,
  occurrences,
  today,
  locale,
  selected,
  plannable,
  onOpen,
}: {
  month: string;
  occurrences: Occurrence[];
  today: string;
  locale: AppLocale;
  selected: ReadonlySet<string>;
  plannable: (occurrence: Occurrence) => boolean;
  onOpen: (occurrences: Occurrence[], title?: string) => void;
}) {
  const t = useTranslations("planner.calendar");
  const byDay = occurrencesByDay(month, occurrences);
  const names = weekdayNames(locale);
  return (
    <div className="overflow-hidden rounded-lg border border-neutral-stroke2 bg-card" role="grid" aria-readonly>
      <div role="row" className="grid grid-cols-7 border-b border-neutral-stroke2">
        {names.map((name) => (
          <div role="columnheader" key={name} className="px-2.5 py-2 text-caption font-semibold text-neutral-fg3">
            {name}
          </div>
        ))}
      </div>
      <div className="grid grid-cols-7">
        {monthGridDays(month).map(({ date, inMonth }) => {
          const list = inMonth ? (byDay.get(date) ?? []) : [];
          const hidden = list.length - VISIBLE_PER_DAY;
          const isToday = date === today;
          return (
            <div
              role="gridcell"
              key={date}
              aria-label={list.length > 0 ? `${date}: ${list.length}` : undefined}
              className={cn(
                "flex min-h-24 min-w-0 flex-col gap-1 border-r border-b border-neutral-stroke2 p-1.5 [&:nth-child(7n)]:border-r-0 [&:nth-last-child(-n+7)]:border-b-0 lg:min-h-26",
                !inMonth && "bg-neutral-bg2",
              )}
            >
              <span
                className={cn(
                  "inline-flex size-7 shrink-0 items-center justify-center rounded-full font-display text-caption font-bold metric",
                  inMonth && date >= today ? "text-neutral-fg1" : "text-neutral-fg3",
                  isToday && "bg-neutral-fg1 text-neutral-bg1",
                )}
                aria-label={isToday ? t("today") : undefined}
              >
                {parseIsoDate(date).getUTCDate()}
              </span>
              {list.slice(0, VISIBLE_PER_DAY).map((occurrence) => (
                <MomentChip
                  key={occurrence.occurrenceId}
                  occurrence={occurrence}
                  size="compact"
                  selected={selected.has(occurrence.occurrenceId)}
                  plannable={plannable(occurrence)}
                  onOpen={(o) => onOpen([o])}
                />
              ))}
              {hidden > 0 ? (
                <button
                  type="button"
                  onClick={() => onOpen(list)}
                  aria-label={t("moreLabel", { count: hidden })}
                  className="inline-flex min-h-7 items-center self-start rounded-sm px-2 text-caption font-semibold text-brand-foreground focus-ring hover:bg-subtle-hover"
                >
                  {t("more", { count: hidden })}
                </button>
              ) : null}
            </div>
          );
        })}
      </div>
    </div>
  );
}
