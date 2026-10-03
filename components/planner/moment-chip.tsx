"use client";

import { useTranslations } from "next-intl";

import { CircleDashed } from "lucide-react";

import type { Occurrence } from "@/lib/types/planner";
import { cn } from "@/lib/utils";

import { usePlannerText } from "./use-planner-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/**
 * One moment on the month calendar. Selected moments use the clay fill;
 * moments already covered by a plan carry a clay dot; unset or estimated
 * dates are marked.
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
        "inline-flex max-w-full items-center gap-1.5 text-left focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none",
        size === "compact" ? "min-h-7 rounded-sm px-2 text-caption font-medium" : "min-h-11 rounded-md px-3 text-body",
        selected
          ? "bg-primary text-primary-foreground hover:bg-primary-hover active:bg-primary-pressed"
          : !plannable
            ? "border border-dashed border-neutral-stroke1 text-neutral-fg3 hover:bg-subtle-hover"
            : occurrence.source === "custom"
              ? "bg-status-success-bg text-status-success-fg hover:bg-subtle-hover"
              : "bg-neutral-bg3 text-neutral-fg1 hover:bg-neutral-bg4 active:bg-neutral-bg5",
        className,
      )}
    >
      {occurrence.coveredByPlan ? (
        <span aria-hidden className={cn("size-2 shrink-0 rounded-full", selected ? "bg-primary-foreground" : "bg-primary")} />
      ) : null}
      {occurrence.dateStatus !== "set" ? (
        <CircleDashed aria-hidden strokeWidth={ICON_STROKE} className="size-3.5 shrink-0" />
      ) : null}
      <span className="truncate">{name}</span>
    </button>
  );
}
