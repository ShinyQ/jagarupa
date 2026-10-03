"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { ChevronLeft, ChevronRight, ClipboardCheck } from "lucide-react";

import { buttonVariants } from "@/components/ui/button";
import { studioRunHref } from "@/lib/nav/seller-menu";
import { plannerPlanHref } from "@/lib/planner/routes";
import type { PlanItem } from "@/lib/types/planner";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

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

  // On the plan page the queue is the main call to action: a clay block with one way in.
  if (!currentRunId) {
    return (
      <nav
        aria-label={t("reviewNav.title")}
        className={cn(
          "flex flex-col gap-4 rounded-lg bg-clay-500 p-4 text-white sm:flex-row sm:items-center md:p-5",
          className,
        )}
      >
        <div className="flex min-w-0 flex-1 items-start gap-3">
          <ClipboardCheck aria-hidden strokeWidth={ICON_STROKE} className="mt-0.5 size-6 shrink-0" />
          <div className="flex min-w-0 flex-col gap-0.5">
            <p className="text-title3">
              {queue.length === 0 ? t("reviewNav.none") : t("reviewNav.count", { count: queue.length })}
            </p>
            <p className="text-caption text-white/90">{t("reviewNav.oneByOne")}</p>
          </div>
        </div>
        {next ? (
          <Link
            href={reviewHref(next, planId)}
            className={buttonVariants({
              variant: "outline",
              size: "lg",
              className: "border-transparent focus-ring-inverse sm:min-w-40",
            })}
          >
            {t("reviewNav.start")}
            {nameOf(next) ? <span className="max-w-40 truncate font-normal">{nameOf(next)}</span> : null}
            <ChevronRight aria-hidden />
          </Link>
        ) : null}
      </nav>
    );
  }

  return (
    <nav
      aria-label={t("reviewNav.title")}
      className={cn("flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4", className)}
    >
      <div className="flex flex-wrap items-center gap-2">
        <ClipboardCheck aria-hidden strokeWidth={ICON_STROKE} className="size-5 text-brand-foreground" />
        <p className="min-w-0 flex-1 text-subtitle font-semibold text-neutral-fg1">
          {queue.length === 0
            ? t("reviewNav.none")
            : index >= 0
              ? t("reviewNav.position", { current: index + 1, total: queue.length })
              : t("reviewNav.count", { count: queue.length })}
        </p>
        <Link
          href={plannerPlanHref(planId)}
          className="inline-flex min-h-11 items-center rounded-sm px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          {t("reviewNav.backToPlan")}
        </Link>
      </div>
      {queue.length > 0 ? (
        <div className="flex flex-wrap gap-2">
          {prev ? (
            <Link href={reviewHref(prev, planId)} className={buttonVariants({ variant: "secondary" })}>
              <ChevronLeft aria-hidden />
              {t("reviewNav.prev")}
            </Link>
          ) : null}
          {next ? (
            <Link
              href={reviewHref(next, planId)}
              className={buttonVariants({ variant: index >= 0 ? "secondary" : "primary" })}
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
