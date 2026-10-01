import { useTranslations } from "next-intl";

import { SummaryRow } from "@/components/health/summary-row";
import type { HealthMetricId, MetricValue } from "@/lib/types/health";

const PLATFORM_ORDER: readonly HealthMetricId[] = [
  "runs",
  "first_pass",
  "final",
  "avg_loops",
  "refusal_rate",
  "safety_events",
  "latency_p50",
  "latency_p95",
  "cost_per_run",
  "cost_per_asset",
];

/** Platform totals across tenants, aggregates only (FR-043). */
export function OpsSummary({
  metrics,
  tenantsIncluded,
}: {
  metrics: MetricValue[];
  tenantsIncluded: number;
}) {
  const t = useTranslations("ops.summary");
  return (
    <div className="flex flex-col gap-2">
      <p className="text-caption text-neutral-fg3">
        {t("tenantsIncluded", { count: tenantsIncluded })}
      </p>
      <SummaryRow metrics={metrics} order={PLATFORM_ORDER} />
    </div>
  );
}
