"use client";

import { useTranslations } from "next-intl";

import { Check, ChevronRight, CircleDashed } from "lucide-react";

import {
  addDays,
  formatMonthShort,
  formatPlanDate,
  parseIsoDate,
  weekStart,
} from "@/lib/planner/format";
import type { AppLocale } from "@/lib/i18n/locale";
import type { Occurrence } from "@/lib/types/planner";
import { cn } from "@/lib/utils";

import { usePlannerText } from "./use-planner-text";

type Week = { start: string; items: Occurrence[] };

function groupByWeek(occurrences: Occurrence[]): { weeks: Week[]; unset: Occurrence[] } {
  const weeks = new Map<string, Occurrence[]>();
  const unset: Occurrence[] = [];
  for (const occurrence of occurrences) {
    if (!occurrence.date) {
      unset.push(occurrence);
      continue;
    }
    const key = weekStart(occurrence.date);
    weeks.set(key, [...(weeks.get(key) ?? []), occurrence]);
  }
  return {
    weeks: [...weeks.entries()]
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([start, items]) => ({ start, items })),
    unset,
  };
}

function AgendaRow({
  occurrence,
  selected,
  plannable,
  locale,
  onOpen,
  onToggle,
}: {
  occurrence: Occurrence;
  selected: boolean;
  plannable: boolean;
  locale: AppLocale;
  onOpen: (occurrence: Occurrence) => void;
  onToggle: (occurrence: Occurrence) => void;
}) {
  const { t, root, momentName } = usePlannerText();
  const name = momentName(occurrence);
  const hint = occurrence.hintKey && root.has(occurrence.hintKey) ? root(occurrence.hintKey) : null;
  const day = occurrence.date ? parseIsoDate(occurrence.date) : null;
  return (
    <li className="flex items-stretch gap-2 border-b border-neutral-stroke2 last:border-b-0">
      <button
        type="button"
        onClick={() => onOpen(occurrence)}
        className="flex min-h-14 min-w-0 flex-1 items-center gap-3 px-3 py-2 text-left focus-ring hover:bg-subtle-hover active:bg-subtle-pressed"
      >
        <span className="flex w-10 shrink-0 flex-col items-center rounded-sm border border-neutral-stroke2 py-1">
          {day ? (
            <>
              <span className="font-mono text-subtitle font-semibold text-neutral-fg1 tabular-nums">
                {day.getUTCDate()}
              </span>
              <span className="text-2xs uppercase text-neutral-fg3">
                {formatMonthShort(occurrence.date as string, locale)}
              </span>
            </>
          ) : (
            <CircleDashed aria-hidden strokeWidth={1.5} className="my-1 size-5 text-status-warning-fg" />
          )}
        </span>
        <span className="flex min-w-0 flex-1 flex-col gap-0.5">
          <span className="flex flex-wrap items-center gap-1.5 text-body font-semibold text-neutral-fg1">
            {name}
            {occurrence.coveredByPlan ? (
              <span className="inline-flex items-center gap-0.5 text-caption font-normal text-status-success-fg">
                <Check aria-hidden strokeWidth={2} className="size-3.5" />
                {t("calendar.covered")}
              </span>
            ) : null}
          </span>
          <span className="truncate text-caption text-neutral-fg3">
            {occurrence.dateStatus === "unset"
              ? t("calendar.unset")
              : occurrence.dateStatus === "unverified"
                ? t("calendar.unverified")
                : (hint ?? t(`kind.${occurrence.kind}`))}
          </span>
        </span>
        <ChevronRight aria-hidden strokeWidth={1.5} className="size-4 shrink-0 text-neutral-fg3" />
      </button>
      <label
        className={cn(
          "flex min-h-11 w-12 shrink-0 cursor-pointer items-center justify-center focus-within:outline-2 focus-within:outline-offset-[-2px] focus-within:outline-[hsl(var(--focus-stroke-inner))]",
          !plannable && "cursor-not-allowed opacity-50",
        )}
      >
        <input
          type="checkbox"
          className="peer sr-only"
          checked={selected}
          disabled={!plannable}
          onChange={() => onToggle(occurrence)}
          aria-label={t("calendar.selectMoment", { name })}
        />
        <span
          aria-hidden
          className={cn(
            "flex size-5 items-center justify-center rounded-[2px] border",
            selected ? "border-primary bg-primary text-primary-foreground" : "border-neutral-fg3 bg-card",
          )}
        >
          {selected ? <Check strokeWidth={2.5} className="size-3.5" /> : null}
        </span>
      </label>
    </li>
  );
}

/** Agenda under 768 px (research R16): moments grouped by ISO week. */
export function MomentAgenda({
  occurrences,
  locale,
  selected,
  plannable,
  onOpen,
  onToggle,
}: {
  occurrences: Occurrence[];
  locale: AppLocale;
  selected: ReadonlySet<string>;
  plannable: (occurrence: Occurrence) => boolean;
  onOpen: (occurrences: Occurrence[]) => void;
  onToggle: (occurrence: Occurrence) => void;
}) {
  const t = useTranslations("planner");
  const { weeks, unset } = groupByWeek(occurrences);
  const sections = [
    ...weeks.map((week) => ({
      key: week.start,
      title: t("calendar.week", {
        start: formatPlanDate(week.start, locale, "short"),
        end: formatPlanDate(addDays(week.start, 6), locale, "short"),
      }),
      items: week.items,
    })),
    ...(unset.length > 0 ? [{ key: "unset", title: t("calendar.unset"), items: unset }] : []),
  ];
  return (
    <div className="flex flex-col gap-3">
      {sections.map((section) => (
        <section key={section.key} aria-label={section.title}>
          <h3 className="mb-1 text-caption font-semibold uppercase text-neutral-fg3">{section.title}</h3>
          <ul className="overflow-hidden rounded-lg border border-neutral-stroke2 bg-card">
            {section.items.map((occurrence) => (
              <AgendaRow
                key={occurrence.occurrenceId}
                occurrence={occurrence}
                locale={locale}
                selected={selected.has(occurrence.occurrenceId)}
                plannable={plannable(occurrence)}
                onOpen={(o) => onOpen([o])}
                onToggle={onToggle}
              />
            ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
