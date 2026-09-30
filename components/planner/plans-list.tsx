"use client";

import Link from "next/link";

import { ChevronRight } from "lucide-react";

import { plannerPlanHref } from "@/lib/planner/routes";
import { addMonths, formatMonth } from "@/lib/planner/format";
import type { Plan } from "@/lib/types/planner";

import { PlanStateChip } from "./state-chip";
import { usePlannerText } from "./use-planner-text";

/** Existing plans with their state and progress (US3). */
export function PlansList({ plans }: { plans: Plan[] }) {
  const { t, locale } = usePlannerText();
  return (
    <ul className="overflow-hidden rounded-lg border border-neutral-stroke2 bg-card">
      {plans.map((plan) => {
        const items = plan.items.filter((item) => item.state !== "cancelled").length;
        const end = addMonths(plan.period.startMonth, Math.max(0, plan.period.months - 1));
        const period =
          plan.period.months > 1
            ? `${formatMonth(plan.period.startMonth, locale)} ${t("common.until")} ${formatMonth(end, locale)}`
            : formatMonth(plan.period.startMonth, locale);
        return (
          <li key={plan.planId} className="border-b border-neutral-stroke2 last:border-b-0">
            <Link
              href={plannerPlanHref(plan.planId)}
              className="flex min-h-16 items-center gap-3 px-4 py-3 outline-hidden focus-ring hover:bg-subtle-hover active:bg-subtle-pressed"
            >
              <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                <span className="truncate text-body font-semibold text-neutral-fg1">{plan.name}</span>
                <span className="text-caption text-neutral-fg3">
                  {period}
                  {" \u00b7 "}
                  {t("plans.items", { count: items })}
                  {plan.totals && plan.state === "active"
                    ? ` \u00b7 ${t("plans.progress", { done: plan.totals.done, total: items })}`
                    : null}
                </span>
              </span>
              <PlanStateChip state={plan.state} />
              <ChevronRight aria-hidden strokeWidth={1.5} className="size-4 shrink-0 text-neutral-fg3" />
            </Link>
          </li>
        );
      })}
    </ul>
  );
}
