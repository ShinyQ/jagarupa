"use client";

import { useTranslations } from "next-intl";

import { Check, CircleDashed } from "lucide-react";

import type { Occurrence } from "@/lib/types/planner";
import { cn } from "@/lib/utils";

import { usePlannerText } from "./use-planner-text";

/**
 * One moment on the calendar. Selected moments use the brand fill; moments
 * already covered by a plan show a check; unset or estimated dates are marked.
 */
export function MomentChip({
  occurrence,
  selected,
  plannable,
  onOpen,
  size = "default",
  className,
}: {
  occurrence: Occurrence;
  selected: boolean;
  plannable: boolean;
  onOpen: (occurrence: Occurrence) => void;
  size?: "default" | "compact";
  className?: string;
}) {
  const t = useTranslations("planner.calendar");
  const { momentName } = usePlannerText();
  const name = momentName(occurrence);
  const status =
    occurrence.dateStatus === "unset"
      ? t("unset")
      : occurrence.dateStatus === "unverified"
        ? t("unverified")
        : null;
  return (
    <button
      type="button"
      onClick={() => onOpen(occurrence)}
      aria-pressed={selected}
      aria-label={[name, status, occurrence.coveredByPlan ? t("covered") : null, selected ? t("selected") : null]
        .filter(Boolean)
        .join(", ")}
      className={cn(
        "inline-flex max-w-full items-center gap-1 rounded-sm border text-left focus-ring transition-colors duration-100 ease-fluent",
        size === "compact" ? "min-h-6 px-1.5 text-caption" : "min-h-11 px-2.5 text-body",
        selected
          ? "border-primary bg-primary text-primary-foreground hover:bg-primary-hover"
          : occurrence.source === "custom"
            ? "border-tone-purple-accent bg-card text-neutral-fg1 hover:bg-subtle-hover"
            : "border-neutral-stroke1 bg-brand-subtle text-brand-subtle-foreground hover:bg-subtle-hover",
        !plannable && !selected && "border-dashed text-neutral-fg2",
        className,
      )}
    >
      {occurrence.coveredByPlan ? <Check aria-hidden strokeWidth={2} className="size-3.5 shrink-0" /> : null}
      {occurrence.dateStatus !== "set" ? (
        <CircleDashed aria-hidden strokeWidth={1.5} className="size-3.5 shrink-0" />
      ) : null}
      <span className="truncate">{name}</span>
    </button>
  );
}
