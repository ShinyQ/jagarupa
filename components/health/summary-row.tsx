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
import { cn } from "@/lib/utils";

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

/**
 * One StatCard per headline metric with n, delta and the small-n hint
 * (FR-013). With `heroMetric` (seller dashboard) that metric leads the row
 * as a teal color block (the brand score) and the row packs two tiles per
 * line on phones.
 */
export function SummaryRow({
  metrics,
  order = HEADLINE_METRICS,
  heroMetric,
}: {
  metrics: MetricValue[];
  order?: readonly HealthMetricId[];
  heroMetric?: HealthMetricId;
}) {
  const { locale } = useHealthLabels();
  const t = useTranslations("health");
  const byId = new Map(metrics.map((m) => [m.metricId, m]));
  const ids = heroMetric
    ? [heroMetric, ...order.filter((id) => id !== heroMetric)]
    : order;
  const shown = ids
    .map((id) => byId.get(id))
    .filter((m): m is MetricValue => Boolean(m));

  return (
    <div
      className={cn(
        "grid gap-3",
        heroMetric
          ? "grid-cols-2 lg:grid-cols-4"
          : "grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4",
      )}
    >
      {shown.map((metric) => {
        const hero = metric.metricId === heroMetric;
        const counted = metric.unit === "count" || metric.unit === "credits";
        const delta = metric.smallN
          ? undefined
          : formatMetricDelta(metric.delta, metric.unit, locale);
        return (
          <StatCard
            key={metric.metricId}
            label={
              hero ? t("summary.brandScore") : t(`metrics.${metric.metricId}`)
            }
            icon={!heroMetric || hero ? ICONS[metric.metricId] : undefined}
            variant={hero ? "block" : "default"}
            tone={hero ? "teal" : metricTone(metric)}
            className={cn(hero && "col-span-2 lg:col-span-1")}
            valueClassName={
              heroMetric && !hero ? "text-title2 md:text-title1" : undefined
            }
            value={formatMetricValue(metric.value, metric.unit, locale)}
            delta={delta}
            invertDelta={LOWER_IS_BETTER.has(metric.metricId)}
            hint={
              metric.smallN ? (
                <SmallNHint
                  n={metric.n}
                  className={hero ? "text-white/85" : undefined}
                />
              ) : counted ? (
                t("summary.vsPrevious")
              ) : (
                t("summary.nHint", { n: metric.n })
              )
            }
            footer={
              metric.target !== null ? (
                <p
                  className={cn(
                    "text-caption",
                    hero ? "text-white/85" : "text-neutral-fg3",
                  )}
                >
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
