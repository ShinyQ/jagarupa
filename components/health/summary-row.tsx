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

import { Card } from "@/components/ui/card";
import { StatCard, type StatTone } from "@/components/ui/stat-card";
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import {
  formatMetricDelta,
  formatMetricValue,
  LOWER_IS_BETTER,
} from "@/lib/health/format";
import type { HealthMetricId, MetricValue, SeriesPoint } from "@/lib/types/health";
import { cn } from "@/lib/utils";

import { CollectingMeter } from "./collecting-meter";
import { SmallNHint } from "./small-n-hint";
import { Sparkline } from "./sparkline";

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

/** Daily series field behind a headline metric, for the tile sparkline. */
const SERIES_KEY: Partial<Record<HealthMetricId, keyof Omit<SeriesPoint, "date">>> = {
  runs: "runs",
  first_pass: "firstPass",
  final: "final",
  avg_loops: "avgLoops",
  rubric: "rubric",
  slop: "slop",
};

/** Brand score target: the kit rubric pass mark (75 of 100). */
export const BRAND_SCORE_TARGET = 75;

function sparkValues(series: SeriesPoint[] | undefined, id: HealthMetricId): number[] {
  const key = SERIES_KEY[id];
  if (!series || !key) return [];
  return series
    .map((p) => p[key])
    .filter((v): v is number => typeof v === "number" && Number.isFinite(v));
}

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
 * (FR-013). With `heroMetric` (seller dashboard) the row speaks seller:
 * plain metric names, the brand score leads as a block whose color follows
 * the value against its target (teal at or above, amber below, neutral while
 * data is collected), rates with too few data points show a "Collecting
 * data" meter instead of a misleading 0%, and tiles with daily data get a
 * sparkline. Operator rows (no `heroMetric`) keep the original wording.
 */
export function SummaryRow({
  metrics,
  order = HEADLINE_METRICS,
  heroMetric,
  series,
}: {
  metrics: MetricValue[];
  order?: readonly HealthMetricId[];
  heroMetric?: HealthMetricId;
  series?: SeriesPoint[];
}) {
  const { locale } = useHealthLabels();
  const t = useTranslations("health");
  const seller = !!heroMetric;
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
        seller
          ? "grid-cols-2 lg:grid-cols-4"
          : "grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4",
      )}
    >
      {shown.map((metric) => {
        const hero = metric.metricId === heroMetric;
        const counted = metric.unit === "count" || metric.unit === "credits";
        const label = seller
          ? t(`sellerMetrics.${metric.metricId}`)
          : t(`metrics.${metric.metricId}`);
        if (hero) {
          return (
            <ScoreBlock
              key={metric.metricId}
              metric={metric}
              label={t("summary.brandScore")}
              spark={sparkValues(series, metric.metricId)}
            />
          );
        }
        if (seller && metric.smallN && !counted) {
          return (
            <Card key={metric.metricId} className="p-4 md:p-5">
              <p className="truncate text-caption text-neutral-fg3">{label}</p>
              <p className="mt-3 text-subtitle font-semibold text-neutral-fg2">
                {t("collecting.title")}
              </p>
              <CollectingMeter n={metric.n} className="mt-2" />
            </Card>
          );
        }
        const delta = metric.smallN
          ? undefined
          : formatMetricDelta(metric.delta, metric.unit, locale);
        const spark = seller ? sparkValues(series, metric.metricId) : [];
        return (
          <StatCard
            key={metric.metricId}
            label={label}
            icon={seller ? undefined : ICONS[metric.metricId]}
            tone={metricTone(metric)}
            valueClassName={seller ? "text-title2 md:text-title1" : undefined}
            value={formatMetricValue(metric.value, metric.unit, locale)}
            delta={delta}
            invertDelta={LOWER_IS_BETTER.has(metric.metricId)}
            sparkline={spark.length > 1 ? <Sparkline values={spark} className="size-full" /> : undefined}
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

/**
 * Seller brand score block (spec 017 B8): teal at or above the target, amber
 * below it, a neutral "Collecting data" card while there are too few promos.
 */
function ScoreBlock({
  metric,
  label,
  spark,
}: {
  metric: MetricValue;
  label: string;
  spark: number[];
}) {
  const { locale } = useHealthLabels();
  const t = useTranslations("health");
  const value = formatMetricValue(metric.value, metric.unit, locale);
  const target = metric.target ?? BRAND_SCORE_TARGET;
  const targetText = formatMetricValue(target, metric.unit, locale);
  const span = "col-span-2 lg:col-span-1";

  if (metric.smallN || metric.value === null) {
    return (
      <Card data-tone="neutral" className={cn(span, "bg-neutral-bg3 p-4 md:p-5")}>
        <p className="text-caption text-neutral-fg2">{label}</p>
        <p className="mt-3 font-display text-title2 text-neutral-fg1">
          {t("collecting.title")}
        </p>
        <CollectingMeter
          n={metric.n}
          onBlock
          className="mt-2"
          message={(left) => t("collecting.moreScore", { count: left })}
        />
        {metric.value !== null ? (
          <p className="mt-2 text-caption text-neutral-fg2 tabular-nums">
            {t("collecting.soFar", { value })}
          </p>
        ) : null}
      </Card>
    );
  }

  const met = metric.value >= target;
  const delta = formatMetricDelta(metric.delta, metric.unit, locale);
  return (
    <Card
      data-tone={met ? "teal" : "amber"}
      className={cn(
        span,
        "border-transparent p-4 md:p-5",
        met ? "bg-teal-500 text-white" : "bg-status-warning-accent text-espresso",
      )}
    >
      <p className={cn("text-caption", met ? "text-white/85" : "text-espresso/80")}>{label}</p>
      <div className="mt-3 flex items-end justify-between gap-3">
        <p className="min-w-0 truncate font-display metric text-title1">{value}</p>
        {spark.length > 1 ? (
          <div className="mb-1 h-8 w-24 shrink-0">
            <Sparkline values={spark} className="size-full" />
          </div>
        ) : null}
      </div>
      <p className={cn("mt-1 text-caption", met ? "text-white/85" : "text-espresso/80")}>
        {t("summary.target", { target: targetText })}{" "}
        {met ? t("targetMet") : t("targetNotMet")}
        {delta ? ` \u00b7 ${delta}` : ""}
      </p>
    </Card>
  );
}
