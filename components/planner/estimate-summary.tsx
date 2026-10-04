"use client";

import { Clock, Coins, Receipt, Wallet } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { StatCard } from "@/components/ui/stat-card";
import { formatCount, formatRupiah } from "@/lib/planner/format";
import type { PlanEstimate } from "@/lib/types/planner";

import { CoverageNote } from "./coverage-note";
import { usePlannerText } from "./use-planner-text";

/** Plan estimate before confirm (FR-016, FR-018): credits, Rupiah, balance and duration. */
export function EstimateSummary({ estimate, loading = false }: { estimate: PlanEstimate | null; loading?: boolean }) {
  const { t, root, locale } = usePlannerText();
  const perkiraan = estimate?.perkiraan ? (
    <Badge appearance="tint" color="warning">
      {t("estimate.perkiraan")}
    </Badge>
  ) : null;
  return (
    <section aria-labelledby="plan-estimate" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center gap-2">
        <h2 id="plan-estimate" className="text-title3 text-neutral-fg1">
          {t("estimate.title")}
        </h2>
        {perkiraan}
      </div>
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <StatCard
          label={t("estimate.maxCredits")}
          value={estimate ? formatCount(estimate.maxCredits, locale) : "0"}
          hint={t("estimate.maxCreditsHint")}
          icon={Coins}
          loading={loading || !estimate}
        />
        <StatCard
          label={t("estimate.typical")}
          value={estimate ? formatRupiah(estimate.typicalIdr) : "0"}
          hint={estimate?.perkiraan ? t("estimate.perkiraan") : t("estimate.typicalHint")}
          icon={Receipt}
          variant="block"
          tone="espresso"
          loading={loading || !estimate}
        />
        <StatCard
          label={t("estimate.available")}
          value={estimate ? formatCount(estimate.availableCredits, locale) : "0"}
          hint={estimate ? root("common.credits", { count: estimate.availableCredits }) : undefined}
          icon={Wallet}
          tone="green"
          loading={loading || !estimate}
        />
        <StatCard
          label={t("estimate.duration")}
          value={
            estimate?.expectedMinutes != null
              ? t("estimate.minutes", { count: estimate.expectedMinutes })
              : t("estimate.none")
          }
          hint={t("estimate.durationHint")}
          icon={Clock}
          tone="brand"
          loading={loading || !estimate}
        />
      </div>
      {estimate && !loading ? <CoverageNote estimate={estimate} /> : null}
    </section>
  );
}
