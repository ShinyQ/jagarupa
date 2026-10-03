"use client";

import { formatPlanDate, groupByOccurrence } from "@/lib/planner/format";
import type { PlanEstimate, PlanItem, PlanState } from "@/lib/types/planner";

import { type ItemActions, ItemCard } from "./item-card";
import { usePlannerText } from "./use-planner-text";

/** Items grouped by moment (FR-029), in dispatch order inside each group. */
export function PlanItems({
  items,
  planId,
  planState,
  products,
  thumbs,
  customNames,
  estimate,
  busyItemId,
  highlighted,
  today,
  ...actions
}: {
  items: PlanItem[];
  planId: string;
  planState: PlanState;
  products: Record<string, string>;
  thumbs?: Record<string, string | null>;
  customNames?: Record<string, string>;
  estimate?: PlanEstimate | null;
  busyItemId?: string | null;
  highlighted?: ReadonlySet<string>;
  today?: string;
} & ItemActions) {
  const { t, locale, itemMomentName } = usePlannerText();
  const estimates = new Map((estimate?.items ?? []).map((e) => [e.itemId, e]));
  return (
    <div className="@container flex flex-col gap-6">
      {groupByOccurrence(items).map((group) => (
        <section key={group.occurrenceId} aria-label={itemMomentName(group.occurrenceId, customNames)} className="flex flex-col gap-2">
          <h3 className="flex flex-wrap items-baseline gap-x-2 text-title3 text-neutral-fg1">
            {itemMomentName(group.occurrenceId, customNames)}
            <span className="font-sans text-caption font-normal text-neutral-fg3">
              {formatPlanDate(group.date, locale, "long")}
            </span>
          </h3>
          <div className="grid gap-3 @xl:grid-cols-2 @4xl:grid-cols-3">
            {group.items.map((item) => (
              <ItemCard
                key={item.itemId}
                item={item}
                planId={planId}
                productName={products[item.productSkuClusterId] ?? t("item.unknownProduct")}
                thumb={thumbs?.[item.productSkuClusterId] ?? null}
                planState={planState}
                estimate={estimates.get(item.itemId) ?? null}
                busy={busyItemId === item.itemId || busyItemId === "*"}
                highlighted={highlighted?.has(item.itemId)}
                today={today}
                {...actions}
              />
            ))}
          </div>
        </section>
      ))}
    </div>
  );
}
