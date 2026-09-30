"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { ChevronLeft, ChevronRight, ClipboardCheck } from "lucide-react";

import { buttonVariants } from "@/components/ui/button";
import { studioRunHref } from "@/lib/nav/seller-menu";
import { plannerPlanHref } from "@/lib/planner/routes";
import type { PlanItem } from "@/lib/types/planner";
import { cn } from "@/lib/utils";

/** "Siap dicek" items with a run, in dispatch order (kept local: this mounts on the Studio run page). */
function reviewQueue(items: readonly PlanItem[]): PlanItem[] {
  return items
    .filter((item) => item.state === "ready" && !!item.latestRunId)
    .sort(
      (a, b) =>
        a.window.start.localeCompare(b.window.start) ||
        a.occurrenceDate.localeCompare(b.occurrenceDate) ||
        a.itemId.localeCompare(b.itemId),
    );
}

function reviewHref(item: PlanItem, planId: string): string {
  return `${studioRunHref(item.latestRunId as string)}?planId=${encodeURIComponent(planId)}`;
}

/**
 * Next and previous "Siap dicek" items of a plan (FR-038, T059). Each item is
 * reviewed on its own run page; there is no approve-all anywhere.
 */
export function ReviewNav({
  planId,
  items,
  currentRunId,
  products,
  className,
}: {
  planId: string;
  items: PlanItem[];
  currentRunId?: string | null;
  products?: Record<string, string>;
  className?: string;
}) {
  const t = useTranslations("planner");
  const queue = reviewQueue(items);
  const index = currentRunId ? queue.findIndex((item) => item.latestRunId === currentRunId) : -1;
  const prev = index > 0 ? queue[index - 1] : null;
  const next = index >= 0 ? (queue[index + 1] ?? null) : (queue[0] ?? null);
  const nameOf = (item: PlanItem) => products?.[item.productSkuClusterId];

  return (
    <nav
      aria-label={t("reviewNav.title")}
      className={cn("flex flex-col gap-2 rounded-lg border border-neutral-stroke2 bg-card p-3", className)}
    >
      <div className="flex flex-wrap items-center gap-2">
        <ClipboardCheck aria-hidden strokeWidth={1.5} className="size-5 text-brand-foreground" />
        <p className="min-w-0 flex-1 text-body font-semibold text-neutral-fg1">
          {queue.length === 0
            ? t("reviewNav.none")
            : index >= 0
              ? t("reviewNav.position", { current: index + 1, total: queue.length })
              : t("reviewNav.count", { count: queue.length })}
        </p>
        <Link
          href={plannerPlanHref(planId)}
          className="inline-flex min-h-11 items-center rounded-sm px-2 text-body text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          {t("reviewNav.backToPlan")}
        </Link>
      </div>
      {queue.length > 0 ? (
        <div className="flex flex-wrap gap-2">
          {prev ? (
            <Link href={reviewHref(prev, planId)} className={buttonVariants({ variant: "outline", className: "min-h-11" })}>
              <ChevronLeft aria-hidden />
              {t("reviewNav.prev")}
            </Link>
          ) : null}
          {next ? (
            <Link
              href={reviewHref(next, planId)}
              className={cn(buttonVariants({ variant: index >= 0 ? "outline" : "primary", className: "min-h-11" }))}
            >
              {index >= 0 ? t("reviewNav.next") : t("reviewNav.start")}
              {nameOf(next) ? <span className="max-w-40 truncate font-normal">{nameOf(next)}</span> : null}
              <ChevronRight aria-hidden />
            </Link>
          ) : null}
        </div>
      ) : null}
      <p className="text-caption text-neutral-fg3">{t("reviewNav.oneByOne")}</p>
    </nav>
  );
}
