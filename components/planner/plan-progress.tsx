"use client";

import { CheckCircle2, Coins, Hourglass, TriangleAlert } from "lucide-react";

import { StatCard } from "@/components/ui/stat-card";
import { formatCount, formatPlanDateTime, formatRupiah } from "@/lib/planner/format";
import type { PlannerTimeZone, PlanTotals } from "@/lib/types/planner";

import { usePlannerText } from "./use-planner-text";

/** Totals row (research R16): Selesai, Menunggu, Perlu perhatian, Kredit terpakai. */
export function PlanProgress({
  totals,
  timeZone,
}: {
  totals: PlanTotals;
  timeZone?: PlannerTimeZone;
}) {
  const { t, locale } = usePlannerText();
  return (
    <section aria-labelledby="plan-progress" className="flex flex-col gap-2">
      <h2 id="plan-progress" className="sr-only">
        {t("progress.title")}
      </h2>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard label={t("progress.done")} value={formatCount(totals.done, locale)} icon={CheckCircle2} tone="green" />
        <StatCard
          label={t("progress.waiting")}
          value={formatCount(totals.waiting, locale)}
          icon={Hourglass}
          tone="brand"
          hint={
            totals.expectedFinishAt
              ? t("progress.expectedFinish", { time: formatPlanDateTime(totals.expectedFinishAt, locale, timeZone) })
              : undefined
          }
        />
        <StatCard
          label={t("progress.attention")}
          value={formatCount(totals.attention, locale)}
          icon={TriangleAlert}
          tone={totals.attention > 0 ? "red" : "teal"}
        />
        <StatCard
          label={t("progress.credits")}
          value={formatCount(totals.creditsSettled, locale)}
          icon={Coins}
          tone="orange"
          hint={
            totals.creditsRefunded > 0
              ? `${t("progress.idr", { idr: formatRupiah(totals.idrActual) })} \u00b7 ${t("progress.refunded", { count: totals.creditsRefunded })}`
              : t("progress.idr", { idr: formatRupiah(totals.idrActual) })
          }
        />
      </div>
    </section>
  );
}
