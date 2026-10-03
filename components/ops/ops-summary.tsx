import { useTranslations } from "next-intl";

import { metricTone } from "@/components/health/summary-row";
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import {
  formatMetricDelta,
  formatMetricValue,
} from "@/lib/health/format";
import type { HealthMetricId, MetricValue } from "@/lib/types/health";

import { type KpiItem, KpiStrip } from "./kpi-strip";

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

/**
 * Platform totals across tenants as a dense KPI strip (FR-043). Counts always
 * show their number; rates and timings under the small-n floor read
 * "Not enough data" with the reading so far in the meta line.
 */
export function OpsSummary({ metrics }: { metrics: MetricValue[] }) {
  const t = useTranslations();
  const { locale } = useHealthLabels();
  const byId = new Map(metrics.map((m) => [m.metricId, m]));

  const items: KpiItem[] = PLATFORM_ORDER.flatMap((id) => {
    const m = byId.get(id);
    if (!m) return [];
    const counted = m.unit === "count" || m.unit === "credits";
    const value = formatMetricValue(m.value, m.unit, locale);
    const thin = !counted && (m.smallN || m.value === null);
    const meta: string[] = [t("ops.kpi.n", { n: m.n })];
    if (thin && m.value !== null) {
      meta.push(t("ops.kpi.soFar", { value }));
    } else if (!m.smallN) {
      const delta = formatMetricDelta(m.delta, m.unit, locale);
      if (delta) meta.push(t("ops.kpi.delta", { delta }));
    }
    if (m.target !== null) {
      meta.push(
        t("ops.kpi.target", {
          target: formatMetricValue(m.target, m.unit, locale),
        }),
      );
    }
    const tone = metricTone(m);
    return [
      {
        id,
        label: t(`health.metrics.${id}`),
        value,
        muted: thin
          ? m.value === null
            ? t("ops.kpi.noData")
            : t("ops.kpi.notEnough")
          : undefined,
        meta: meta.join(" · "),
        tone: thin ? "neutral" : tone === "red" ? "bad" : "neutral",
      } satisfies KpiItem,
    ];
  });

  return <KpiStrip items={items} aria-label={t("ops.summary.title")} />;
}
