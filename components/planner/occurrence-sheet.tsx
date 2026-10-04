"use client";

import Link from "next/link";

import { CalendarClock, Check, CircleDashed, Info } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button, buttonVariants } from "@/components/ui/button";
import {
  Drawer,
  DrawerBody,
  DrawerContent,
  DrawerDescription,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import { MessageBar } from "@/components/ui/message-bar";
import { PLANNER_NEW_HREF } from "@/lib/planner/routes";
import {
  formatMonth,
  formatPlanDate,
  horizonEnd,
  isLateOccurrence,
  monthOf,
  plannability,
} from "@/lib/planner/format";
import { PLANNER_LIMITS } from "@/lib/types/planner";
import type { Occurrence } from "@/lib/types/planner";

import { usePlannerText } from "./use-planner-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** Bottom sheet on phones, side sheet from `md` (research R16). */
export const SHEET_CLASSES =
  "max-md:inset-x-0 max-md:top-auto max-md:bottom-0 max-md:h-auto max-md:max-h-[85dvh] max-md:max-w-none max-md:rounded-t-2xl max-md:border-x-0 max-md:border-t";

function OccurrenceDetail({
  occurrence,
  today,
  selected,
  onToggle,
}: {
  occurrence: Occurrence;
  today: string;
  selected: boolean;
  onToggle: (occurrence: Occurrence) => void;
}) {
  const { t, root, locale, momentName, label } = usePlannerText();
  const reason = plannability(occurrence, today);
  const plannable = reason === "ok";
  const late = plannable && isLateOccurrence(occurrence, today);
  const hint = occurrence.hintKey && root.has(occurrence.hintKey) ? root(occurrence.hintKey) : null;
  const joiner = t("common.until");
  const range = (start?: string | null, end?: string | null) =>
    start && end && end !== start
      ? `${formatPlanDate(start, locale, "short")} ${joiner} ${formatPlanDate(end, locale)}`
      : formatPlanDate(start, locale);

  return (
    <section className="flex flex-col gap-3 border-b border-neutral-stroke2 pb-4 last:border-b-0">
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="text-subtitle font-semibold text-neutral-fg1">{momentName(occurrence)}</h3>
        <Badge appearance="outline" color="neutral">
          {t(`kind.${occurrence.kind}`)}
        </Badge>
        {occurrence.coveredByPlan ? (
          <Badge appearance="tint" color="success">
            <Check aria-hidden className="size-3" />
            {t("calendar.covered")}
          </Badge>
        ) : null}
      </div>
      <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1.5 text-body">
        <dt className="text-neutral-fg3">{t("sheet.date")}</dt>
        <dd className="text-neutral-fg1">
          {occurrence.dateStatus === "unset" || !occurrence.date ? (
            <span className="inline-flex items-center gap-1 text-status-warning-fg">
              <CircleDashed aria-hidden className="size-4" strokeWidth={ICON_STROKE} />
              {t("calendar.unset")}
            </span>
          ) : (
            <>
              {range(occurrence.date, occurrence.endDate)}
              {occurrence.dateStatus === "unverified" ? (
                <Badge appearance="tint" color="warning" className="ml-2">
                  {t("estimate.perkiraan")}
                </Badge>
              ) : null}
            </>
          )}
        </dd>
        {occurrence.windowStart ? (
          <>
            <dt className="text-neutral-fg3">{t("sheet.window")}</dt>
            <dd className="text-neutral-fg1">{range(occurrence.windowStart, occurrence.windowEnd)}</dd>
          </>
        ) : null}
        {occurrence.leadStart ? (
          <>
            <dt className="text-neutral-fg3">{t("sheet.lead")}</dt>
            <dd className="text-neutral-fg1">{formatPlanDate(occurrence.leadStart, locale)}</dd>
          </>
        ) : null}
        {occurrence.latestStart ? (
          <>
            <dt className="text-neutral-fg3">{t("sheet.latestStart")}</dt>
            <dd className="text-neutral-fg1">{formatPlanDate(occurrence.latestStart, locale)}</dd>
          </>
        ) : null}
        {occurrence.suggestedChannels?.length ? (
          <>
            <dt className="text-neutral-fg3">{t("sheet.channels")}</dt>
            <dd className="text-neutral-fg1">
              {occurrence.suggestedChannels
                .map((id) => label(`studio.channels.${id}`, id.replace(/_/g, " ")))
                .join(", ")}
            </dd>
          </>
        ) : null}
      </dl>
      {hint ? <p className="text-body text-neutral-fg2">{hint}</p> : null}
      {occurrence.dateStatus === "unverified" && occurrence.sourceNote ? (
        <p className="flex items-start gap-1.5 text-caption text-neutral-fg3">
          <Info aria-hidden strokeWidth={ICON_STROKE} className="mt-0.5 size-3.5 shrink-0" />
          {t("sheet.unverifiedNote")}
        </p>
      ) : null}
      {!plannable ? (
        <MessageBar intent="warning" icon={<CalendarClock />}>
          {reason === "unset"
            ? t("sheet.unsetBody")
            : reason === "beyond"
              ? t("sheet.beyond", {
                  max: PLANNER_LIMITS.maxMonths,
                  month: formatMonth(horizonEnd(today), locale),
                })
              : t("sheet.tooLate")}
        </MessageBar>
      ) : (
        <>
        {late ? (
          <MessageBar intent="warning" icon={<CalendarClock />}>
            {t("item.late")}
          </MessageBar>
        ) : null}
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant={selected ? "outline" : "primary"}
            className="min-h-11"
            onClick={() => onToggle(occurrence)}
            aria-pressed={selected}
          >
            {selected ? t("sheet.unselect") : t("sheet.select")}
          </Button>
          <Link
            href={`${PLANNER_NEW_HREF}?occ=${encodeURIComponent(occurrence.occurrenceId)}&from=${monthOf(occurrence.date ?? today)}`}
            className={buttonVariants({ variant: "outline", className: "min-h-11" })}
          >
            {t("sheet.startPlan")}
          </Link>
        </div>
        </>
      )}
    </section>
  );
}

/** Moment detail: dates, lead time, latest start, hint and select (T033). */
export function OccurrenceSheet({
  occurrences,
  open,
  onOpenChange,
  today,
  selected,
  onToggle,
  title,
}: {
  occurrences: Occurrence[];
  open: boolean;
  onOpenChange: (open: boolean) => void;
  today: string;
  selected: ReadonlySet<string>;
  onToggle: (occurrence: Occurrence) => void;
  title?: string;
}) {
  const { t, momentName } = usePlannerText();
  const heading = title ?? (occurrences[0] ? momentName(occurrences[0]) : t("sheet.title"));
  return (
    <Drawer open={open} onOpenChange={onOpenChange}>
      <DrawerContent size="md" className={SHEET_CLASSES}>
        <DrawerHeader closeLabel={t("common.close")}>
          <DrawerTitle>{heading}</DrawerTitle>
          <DrawerDescription>{t("sheet.description")}</DrawerDescription>
        </DrawerHeader>
        <DrawerBody className="flex flex-col gap-4">
          {occurrences.map((occurrence) => (
            <OccurrenceDetail
              key={occurrence.occurrenceId}
              occurrence={occurrence}
              today={today}
              selected={selected.has(occurrence.occurrenceId)}
              onToggle={onToggle}
            />
          ))}
        </DrawerBody>
        <DrawerFooter>
          <Button type="button" variant="outline" className="min-h-11" onClick={() => onOpenChange(false)}>
            {t("common.close")}
          </Button>
        </DrawerFooter>
      </DrawerContent>
    </Drawer>
  );
}
