"use client";

import { Check, CircleDashed } from "lucide-react";

import { daysBetween, formatMonthShort, formatPlanDate, parseIsoDate } from "@/lib/planner/format";
import type { AppLocale } from "@/lib/i18n/locale";
import type { Occurrence } from "@/lib/types/planner";
import { cn } from "@/lib/utils";

import { usePlannerText } from "./use-planner-text";
import { ICON_STROKE, ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

/** Moments sorted by date; moments without a date go last. */
export function sortByDate(occurrences: Occurrence[]): Occurrence[] {
  return [...occurrences].sort((a, b) => {
    if (!a.date) return b.date ? 1 : 0;
    if (!b.date) return -1;
    return a.date.localeCompare(b.date);
  });
}

/** The nearest moment that is today or still ahead (ongoing moments count as today). */
export function nextMomentOf(occurrences: Occurrence[], today: string): Occurrence | null {
  return (
    sortByDate(occurrences).find(
      (o) => o.dateStatus !== "unset" && !!o.date && (o.endDate ?? o.date) >= today,
    ) ?? null
  );
}

function SelectToggle({
  occurrence,
  selected,
  plannable,
  inverse,
  onToggle,
}: {
  occurrence: Occurrence;
  selected: boolean;
  plannable: boolean;
  inverse: boolean;
  onToggle: (occurrence: Occurrence) => void;
}) {
  const { t, momentName } = usePlannerText();
  if (!plannable) return null;
  const name = momentName(occurrence);
  const box = (
    <span
      aria-hidden
      className={cn(
        "flex size-6 shrink-0 items-center justify-center rounded-sm border-2 transition-colors duration-150 ease-jr motion-reduce:transition-none",
        selected ? "border-primary bg-primary text-primary-foreground" : "border-neutral-stroke1 bg-card",
      )}
    >
      {selected ? <Check strokeWidth={ICON_STROKE_BOLD} className="size-4" /> : null}
    </span>
  );

  // The teal block shows its checkbox as a labeled "Pick" pill under its content, never a stray box.
  if (inverse) {
    return (
      <label
        className={cn(
          "inline-flex min-h-11 cursor-pointer self-start items-center gap-2 rounded-full pr-4 pl-2.5 text-body font-semibold transition-colors duration-150 ease-jr motion-reduce:transition-none",
          "has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-2 has-[:focus-visible]:outline-white",
          selected ? "bg-white text-teal-700 hover:bg-teal-50" : "bg-teal-700 text-white hover:bg-teal-800",
        )}
      >
        <input type="checkbox" className="peer sr-only" checked={selected} onChange={() => onToggle(occurrence)} />
        <span
          aria-hidden
          className={cn(
            "flex size-5 shrink-0 items-center justify-center rounded-sm border-2",
            selected ? "border-teal-700 bg-teal-700 text-white" : "border-white/90",
          )}
        >
          {selected ? <Check strokeWidth={ICON_STROKE_BOLD} className="size-3.5" /> : null}
        </span>
        <span>{selected ? t("calendar.picked") : t("calendar.pick")}</span>
        <span className="sr-only">{name}</span>
      </label>
    );
  }

  return (
    <label
      className={cn(
        "absolute top-1 right-1 flex size-11 cursor-pointer items-center justify-center rounded-md",
        "has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-[-2px] has-[:focus-visible]:outline-[hsl(var(--focus-stroke-inner))]",
      )}
    >
      <input
        type="checkbox"
        className="peer sr-only"
        checked={selected}
        onChange={() => onToggle(occurrence)}
        aria-label={t("calendar.selectMoment", { name })}
      />
      {box}
    </label>
  );
}

/**
 * One moment as a card. The nearest upcoming moment is `featured`: a solid
 * teal block with the days left in the display face; the rest are white cards
 * led by their date.
 */
export function MomentCard({
  occurrence,
  today,
  locale,
  featured = false,
  selected,
  plannable,
  onOpen,
  onToggle,
  className,
}: {
  occurrence: Occurrence;
  today: string;
  locale: AppLocale;
  featured?: boolean;
  selected: boolean;
  plannable: boolean;
  onOpen: (occurrence: Occurrence) => void;
  onToggle: (occurrence: Occurrence) => void;
  className?: string;
}) {
  const { t, root, momentName } = usePlannerText();
  const name = momentName(occurrence);
  const hint = occurrence.hintKey && root.has(occurrence.hintKey) ? root(occurrence.hintKey) : null;
  const sub =
    occurrence.dateStatus === "unset"
      ? t("calendar.unset")
      : occurrence.dateStatus === "unverified"
        ? t("calendar.unverified")
        : (hint ?? t(`kind.${occurrence.kind}`));
  const past = !!occurrence.date && (occurrence.endDate ?? occurrence.date) < today;
  const status = [sub, occurrence.coveredByPlan ? t("calendar.covered") : null, selected ? t("calendar.selected") : null]
    .filter(Boolean)
    .join(", ");

  if (featured && occurrence.date) {
    const days = Math.max(0, daysBetween(today, occurrence.date));
    return (
      <div
        className={cn(
          "relative flex flex-col rounded-lg bg-teal-500 text-white",
          selected && "outline-3 outline-offset-2 outline-primary",
          className,
        )}
      >
        <button
          type="button"
          onClick={() => onOpen(occurrence)}
          aria-label={`${name}, ${status}`}
          className="flex w-full flex-1 flex-col gap-3 rounded-t-lg p-4 pb-3 text-left outline-hidden focus-ring-inverse transition-colors duration-150 ease-jr hover:bg-teal-600 motion-reduce:transition-none"
        >
          <span className="text-caption font-semibold text-white/90">{t("calendar.nextMoment")}</span>
          <span className="flex items-end gap-2">
            {days === 0 ? (
              <span className="font-display text-title1 leading-none font-extrabold">{t("calendar.today")}</span>
            ) : (
              <>
                <span className="font-display text-large-title leading-none font-extrabold metric">{days}</span>
                <span className="pb-1 text-body font-semibold">{t("calendar.daysLeft", { count: days })}</span>
              </>
            )}
          </span>
          <span className="flex min-w-0 flex-col gap-0.5">
            <span className="text-subtitle font-semibold">{name}</span>
            <span className="text-caption text-white/90">
              {formatPlanDate(occurrence.date, locale, "long")}
            </span>
          </span>
          {occurrence.coveredByPlan ? (
            <span className="inline-flex items-center gap-1.5 self-start rounded-full bg-teal-700 px-2.5 py-1 text-caption font-semibold">
              <span aria-hidden className="size-2 rounded-full bg-clay-300" />
              {t("calendar.covered")}
            </span>
          ) : null}
        </button>
        {plannable ? (
          <div className="px-4 pb-4">
            <SelectToggle
              occurrence={occurrence}
              selected={selected}
              plannable={plannable}
              inverse
              onToggle={onToggle}
            />
          </div>
        ) : null}
      </div>
    );
  }

  const day = occurrence.date ? parseIsoDate(occurrence.date) : null;
  return (
    <div
      className={cn(
        "relative flex rounded-lg border bg-card",
        selected ? "border-transparent outline-3 outline-primary" : "border-neutral-stroke2",
        className,
      )}
    >
      <button
        type="button"
        onClick={() => onOpen(occurrence)}
        aria-label={`${name}, ${status}`}
        className={cn(
          "flex min-h-36 w-full flex-col gap-3 rounded-lg p-4 pr-14 text-left outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed motion-reduce:transition-none",
          past && "text-neutral-fg3",
        )}
      >
        {day ? (
          <span className="flex items-baseline gap-1.5">
            <span className={cn("font-display text-title1 leading-none font-extrabold metric", past ? "text-neutral-fg3" : "text-neutral-fg1")}>
              {day.getUTCDate()}
            </span>
            <span className="text-caption font-semibold text-neutral-fg3 uppercase">
              {formatMonthShort(occurrence.date as string, locale)}
            </span>
          </span>
        ) : (
          <CircleDashed aria-hidden strokeWidth={ICON_STROKE} className="size-8 text-status-warning-fg" />
        )}
        <span className="flex min-w-0 flex-col gap-0.5">
          <span className={cn("line-clamp-2 text-subtitle font-semibold", past ? "text-neutral-fg3" : "text-neutral-fg1")}>
            {name}
          </span>
          <span className="line-clamp-2 text-caption text-neutral-fg3">{sub}</span>
        </span>
        {occurrence.coveredByPlan ? (
          <span className="inline-flex items-center gap-1.5 self-start rounded-full bg-brand-subtle px-2.5 py-1 text-caption font-semibold text-brand-subtle-foreground">
            <span aria-hidden className="size-2 rounded-full bg-primary" />
            {t("calendar.covered")}
          </span>
        ) : null}
      </button>
      <SelectToggle
        occurrence={occurrence}
        selected={selected}
        plannable={plannable}
        inverse={false}
        onToggle={onToggle}
      />
    </div>
  );
}

/**
 * Phone timeline (under 768 px): the month's moments as horizontally
 * scrolling cards in date order, starting at the nearest upcoming one (a teal
 * block). Past moments show only when nothing in the month is still ahead.
 */
export function MomentTimeline({
  occurrences,
  today,
  locale,
  nextId,
  selected,
  plannable,
  onOpen,
  onToggle,
  label,
}: {
  occurrences: Occurrence[];
  today: string;
  locale: AppLocale;
  nextId: string | null;
  selected: ReadonlySet<string>;
  plannable: (occurrence: Occurrence) => boolean;
  onOpen: (occurrences: Occurrence[]) => void;
  onToggle: (occurrence: Occurrence) => void;
  label: string;
}) {
  const sorted = sortByDate(occurrences);
  const ahead = sorted.filter((o) => !o.date || (o.endDate ?? o.date) >= today);
  const list = ahead.length > 0 ? ahead : sorted;
  return (
    <ul
      aria-label={label}
      className="scrollbar-none -mx-4 -my-2 flex snap-x snap-mandatory scroll-px-4 gap-3 overflow-x-auto px-4 py-2"
    >
      {list.map((occurrence) => (
        <li key={occurrence.occurrenceId} className="flex w-[15.5rem] shrink-0 snap-start">
          <MomentCard
            occurrence={occurrence}
            today={today}
            locale={locale}
            featured={occurrence.occurrenceId === nextId}
            selected={selected.has(occurrence.occurrenceId)}
            plannable={plannable(occurrence)}
            onOpen={(o) => onOpen([o])}
            onToggle={onToggle}
            className="w-full"
          />
        </li>
      ))}
    </ul>
  );
}
