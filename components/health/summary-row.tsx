import { useTranslations } from "next-intl";

import {
  Ban,
  Coins,
  Gauge,
  type LucideIcon,
  Repeat,
  ScanSearch,
  ShieldAlert,
  ShieldCheck,
  Timer,
  Wallet,
} from "lucide-react";

import { StatCard, type StatTone } from "@/components/ui/stat-card";
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import {
  formatMetricDelta,
  formatMetricValue,
  LOWER_IS_BETTER,
} from "@/lib/health/format";
import type { HealthMetricId, MetricValue } from "@/lib/types/health";

import { SmallNHint } from "./small-n-hint";

/** Headline metrics in display order; the rest live in their own sections. */
export const HEADLINE_METRICS: readonly HealthMetricId[] = [
  "runs",
  "first_pass",
  "final",
  "avg_loops",
  "rubric",
  "slop",
  "cost_per_asset",
  "credits_available",
];

const ICONS: Partial<Record<HealthMetricId, LucideIcon>> = {
  runs: Gauge,
  first_pass: ShieldCheck,
  final: ShieldCheck,
  avg_loops: Repeat,
  rubric: ScanSearch,
  slop: ScanSearch,
  cost_per_asset: Wallet,
  credits_available: Coins,
  latency_p50: Timer,
  latency_p95: Timer,
  cost_per_run: Wallet,
  safety_events: ShieldAlert,
  fidelity: ShieldCheck,
  refusal_rate: Ban,
};

/**
 * Tone rules (brand guidelines): red only for a failure (target missed or a
 * safety event), green only for a met target, brand otherwise.
 */
export function metricTone(metric: MetricValue): StatTone {
  if (metric.metricId === "safety_events" && (metric.value ?? 0) > 0) {
    return "red";
  }
  if (metric.targetMet === false) return "red";
  if (metric.targetMet === true) return "green";
  return "brand";
}

/** One StatCard per headline metric with n, delta and the small-n hint (FR-013). */
export function SummaryRow({
  metrics,
  order = HEADLINE_METRICS,
}: {
  metrics: MetricValue[];
  order?: readonly HealthMetricId[];
}) {
  const { locale } = useHealthLabels();
  const t = useTranslations("health");
  const byId = new Map(metrics.map((m) => [m.metricId, m]));
  const shown = order
    .map((id) => byId.get(id))
    .filter((m): m is MetricValue => Boolean(m));

  return (
    <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
      {shown.map((metric) => {
        const counted = metric.unit === "count" || metric.unit === "credits";
        const delta = metric.smallN
          ? undefined
          : formatMetricDelta(metric.delta, metric.unit, locale);
        return (
          <StatCard
            key={metric.metricId}
            label={t(`metrics.${metric.metricId}`)}
            icon={ICONS[metric.metricId]}
            tone={metricTone(metric)}
            value={formatMetricValue(metric.value, metric.unit, locale)}
            delta={delta}
            invertDelta={LOWER_IS_BETTER.has(metric.metricId)}
            hint={
              metric.smallN ? (
                <SmallNHint n={metric.n} />
              ) : counted ? (
                t("summary.vsPrevious")
              ) : (
                t("summary.nHint", { n: metric.n })
              )
            }
            footer={
              metric.target !== null ? (
                <p className="text-caption text-neutral-fg3">
                  {t("summary.target", {
                    target: formatMetricValue(metric.target, metric.unit, locale),
                  })}
                  {" "}
                  {metric.targetMet === null
                    ? null
                    : metric.targetMet
                      ? t("targetMet")
                      : t("targetNotMet")}
                </p>
              ) : undefined
            }
          />
        );
      })}
    </div>
  );
}
