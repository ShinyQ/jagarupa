"use client";

import Link from "next/link";

import { ChevronRight } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { plannerPlanHref } from "@/lib/planner/routes";
import { addMonths, formatMonth } from "@/lib/planner/format";
import type { Plan } from "@/lib/types/planner";

import { PlanStateChip } from "./state-chip";
import { usePlannerText } from "./use-planner-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** Existing plans as cards with their state, a progress bar and plain-language pills (US3). */
export function PlansList({ plans }: { plans: Plan[] }) {
  const { t, locale } = usePlannerText();
  return (
    <ul className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
      {plans.map((plan) => {
        const items = plan.items.filter((item) => item.state !== "cancelled").length;
        const ready = plan.items.filter((item) => item.state === "ready" && !!item.latestRunId).length;
        const end = addMonths(plan.period.startMonth, Math.max(0, plan.period.months - 1));
        const period =
          plan.period.months > 1
            ? `${formatMonth(plan.period.startMonth, locale)} ${t("common.until")} ${formatMonth(end, locale)}`
            : formatMonth(plan.period.startMonth, locale);
        const totals = plan.state === "draft" ? null : plan.totals;
        const share = totals && items > 0 ? Math.min(100, Math.round((totals.done / items) * 100)) : 0;
        return (
          <li key={plan.planId} className="flex">
            <Link
              href={plannerPlanHref(plan.planId)}
              className="flex w-full flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4 outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed motion-reduce:transition-none md:p-5"
            >
              <span className="flex items-center justify-between gap-2">
                <PlanStateChip state={plan.state} />
                <ChevronRight aria-hidden strokeWidth={ICON_STROKE} className="size-5 shrink-0 text-neutral-fg3" />
              </span>
              <span className="flex min-w-0 flex-col gap-0.5">
                <span className="line-clamp-2 text-title3 text-neutral-fg1">{plan.name}</span>
                <span className="text-caption text-neutral-fg3">{period}</span>
              </span>
              {totals ? (
                <span aria-hidden className="block h-1.5 overflow-hidden rounded-full bg-neutral-bg3">
                  <span className="block h-full rounded-full bg-teal-500" style={{ width: `${share}%` }} />
                </span>
              ) : null}
              <span className="mt-auto flex flex-wrap gap-1.5">
                <Badge appearance="tint" color="neutral" size="lg">
                  {t("plans.items", { count: items })}
                </Badge>
                {totals ? (
                  <Badge appearance="tint" color="success" size="lg">
                    {t("plans.progress", { done: totals.done, total: items })}
                  </Badge>
                ) : null}
                {ready > 0 ? (
                  <Badge appearance="tint" color="brand" size="lg">
                    {t("reviewNav.count", { count: ready })}
                  </Badge>
                ) : null}
                {totals && totals.attention > 0 ? (
                  <Badge appearance="tint" color="warning" size="lg">
                    {t("plans.attention", { count: totals.attention })}
                  </Badge>
                ) : null}
              </span>
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
