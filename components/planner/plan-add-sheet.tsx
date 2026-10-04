"use client";

import { useEffect, useState, useTransition } from "react";

import { Check } from "lucide-react";

import { FOCUS_RING_WITHIN } from "@/components/campaign/form-bits";
import { Button } from "@/components/ui/button";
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
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { getPlannerCalendar } from "@/lib/actions/planner/get-calendar";
import { patchPlan } from "@/lib/actions/planner/patch-plan";
import { addMonths, formatPlanDate, isPlannable, monthOf } from "@/lib/planner/format";
import type { ProductOption } from "@/lib/types/campaign";
import { type Occurrence, type Plan, PLANNER_LIMITS } from "@/lib/types/planner";
import { cn } from "@/lib/utils";

import { SHEET_CLASSES } from "./occurrence-sheet";
import { usePlannerText } from "./use-planner-text";
import { ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

function CheckRow({
  checked,
  onToggle,
  title,
  note,
}: {
  checked: boolean;
  onToggle: () => void;
  title: string;
  note?: string;
}) {
  return (
    <li className="border-b border-neutral-stroke2 last:border-b-0">
      <label
        className={cn(
          "flex min-h-12 cursor-pointer items-center gap-3 px-3 py-2 hover:bg-subtle-hover",
          FOCUS_RING_WITHIN,
          checked && "bg-brand-subtle",
        )}
      >
        <input type="checkbox" className="sr-only" checked={checked} onChange={onToggle} />
        <span
          aria-hidden
          className={cn(
            "flex size-5 shrink-0 items-center justify-center rounded-sm border",
            checked ? "border-primary bg-primary text-primary-foreground" : "border-neutral-fg3 bg-card",
          )}
        >
          {checked ? <Check strokeWidth={ICON_STROKE_BOLD} className="size-3.5" /> : null}
        </span>
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="text-body font-semibold text-neutral-fg1">{title}</span>
          {note ? <span className="text-caption text-neutral-fg3">{note}</span> : null}
        </span>
      </label>
    </li>
  );
}

const toggle = (list: string[], id: string) => (list.includes(id) ? list.filter((v) => v !== id) : [...list, id]);

/**
 * Add moments or products to a plan (FR-043, FR-033). New moments get an
 * item per product of the plan, new products an item per moment; picking both
 * adds only the new pairs. New items arrive as drafts to confirm.
 */
export function PlanAddSheet({
  plan,
  productOptions,
  today,
  onOpenChange,
  onSaved,
}: {
  plan: Plan;
  productOptions: ProductOption[];
  today: string;
  onOpenChange: (open: boolean) => void;
  onSaved: (plan: Plan) => void;
}) {
  const { t, locale, momentName, error: errorText } = usePlannerText();
  const [occurrences, setOccurrences] = useState<Occurrence[] | null>(null);
  const [moments, setMoments] = useState<string[]>([]);
  const [skus, setSkus] = useState<string[]>([]);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  const live = plan.items.filter((item) => item.state !== "cancelled");
  const planOccurrences = new Set(live.map((item) => item.occurrenceId));
  const planSkus = new Set(live.map((item) => item.productSkuClusterId));
  const lastMonth = addMonths(plan.period.startMonth, plan.period.months - 1);

  useEffect(() => {
    let cancelled = false;
    const from = plan.period.startMonth < monthOf(today) ? monthOf(today) : plan.period.startMonth;
    void getPlannerCalendar(from, 3).then((result) => {
      if (cancelled) return;
      if (result.ok) {
        setOccurrences(
          result.data.occurrences.filter(
            (o) =>
              !!o.date &&
              monthOf(o.date) >= plan.period.startMonth &&
              monthOf(o.date) <= lastMonth &&
              isPlannable(o, today) &&
              !planOccurrences.has(o.occurrenceId),
          ),
        );
      } else {
        setError(result.error);
        setOccurrences([]);
      }
    });
    return () => {
      cancelled = true;
    };
    // Load once per open sheet (the sheet mounts fresh each time it opens).
  }, []);

  const newProducts = productOptions.filter((p) => !planSkus.has(p.skuClusterId));
  const added =
    moments.length > 0 && skus.length > 0
      ? moments.length * skus.length
      : moments.length * planSkus.size + skus.length * planOccurrences.size;
  const tooMany = live.length + added > PLANNER_LIMITS.maxItemsPerPlan;

  function save() {
    setError(null);
    startTransition(async () => {
      const result = await patchPlan(plan.planId, plan.etag, {
        addOccurrenceIds: moments,
        addProductSkuClusterIds: skus,
      });
      if (!result.ok) {
        setError(result.error);
        return;
      }
      onSaved(result.data);
      onOpenChange(false);
    });
  }

  return (
    <Drawer open onOpenChange={onOpenChange}>
      <DrawerContent size="lg" className={SHEET_CLASSES}>
        <DrawerHeader closeLabel={t("common.close")}>
          <DrawerTitle>{t("add.title")}</DrawerTitle>
          <DrawerDescription>{t("add.hint")}</DrawerDescription>
        </DrawerHeader>
        <DrawerBody className="flex flex-col gap-4">
          <section aria-labelledby="add-moments" className="flex flex-col gap-2">
            <h3 id="add-moments" className="text-body font-semibold text-neutral-fg1">
              {t("add.moments")}
            </h3>
            {occurrences === null ? (
              <p className="text-caption text-neutral-fg3">{t("add.loading")}</p>
            ) : occurrences.length === 0 ? (
              <p className="text-caption text-neutral-fg3">{t("add.noMoments")}</p>
            ) : (
              <ul className="overflow-hidden rounded-md border border-neutral-stroke2">
                {occurrences.map((o) => (
                  <CheckRow
                    key={o.occurrenceId}
                    checked={moments.includes(o.occurrenceId)}
                    onToggle={() => setMoments((list) => toggle(list, o.occurrenceId))}
                    title={momentName(o)}
                    note={formatPlanDate(o.date, locale, "long")}
                  />
                ))}
              </ul>
            )}
          </section>
          <section aria-labelledby="add-products" className="flex flex-col gap-2">
            <h3 id="add-products" className="text-body font-semibold text-neutral-fg1">
              {t("add.products")}
            </h3>
            {newProducts.length === 0 ? (
              <p className="text-caption text-neutral-fg3">{t("add.noProducts")}</p>
            ) : (
              <ul className="overflow-hidden rounded-md border border-neutral-stroke2">
                {newProducts.map((p) => (
                  <CheckRow
                    key={p.skuClusterId}
                    checked={skus.includes(p.skuClusterId)}
                    onToggle={() => setSkus((list) => toggle(list, p.skuClusterId))}
                    title={p.name}
                    note={p.cutoutReady ? undefined : t("attention.PRODUCT_NOT_READY")}
                  />
                ))}
              </ul>
            )}
          </section>
          {tooMany ? (
            <MessageBar intent="warning">{t("wizard.tooManyItems", { max: PLANNER_LIMITS.maxItemsPerPlan })}</MessageBar>
          ) : null}
          {error ? <MessageBar intent="error">{errorText(error)}</MessageBar> : null}
        </DrawerBody>
        <DrawerFooter>
          <Button
            type="button"
            className="min-h-11"
            onClick={save}
            disabled={pending || added === 0 || tooMany || skus.length > PLANNER_LIMITS.maxProductsPerPlan}
          >
            {pending ? t("common.saving") : t("add.save", { count: added })}
          </Button>
          <Button type="button" variant="outline" className="min-h-11" onClick={() => onOpenChange(false)} disabled={pending}>
            {t("common.cancel")}
          </Button>
        </DrawerFooter>
      </DrawerContent>
    </Drawer>
  );
}
