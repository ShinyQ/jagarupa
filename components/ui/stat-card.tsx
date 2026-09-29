import type { ReactNode } from "react";

import {
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  type LucideIcon,
} from "lucide-react";

import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";

/**
 * StatCard: Fluent 2 KPI tile shared by the dashboard, analytics, models and
 * users overviews. A 3px tone accent along the top edge, a caption label with
 * an optional tinted icon badge, a Title1 tabular metric, then an arrow +
 * colored delta, hint, optional sparkline and footer. Flat: no gradients,
 * glows or hover movement.
 */

export type StatTone = "brand" | "green" | "teal" | "orange" | "purple" | "red";
export type StatTrend = "up" | "down" | "neutral";

/** Tinted badge: tone fg on tone bg is an AA pair in both themes. */
const badgeTone: Record<StatTone, string> = {
  brand: "bg-tone-brand-bg text-tone-brand-fg",
  green: "bg-tone-green-bg text-tone-green-fg",
  teal: "bg-tone-teal-bg text-tone-teal-fg",
  orange: "bg-tone-orange-bg text-tone-orange-fg",
  purple: "bg-tone-purple-bg text-tone-purple-fg",
  red: "bg-tone-red-bg text-tone-red-fg",
};

const accentTone: Record<StatTone, string> = {
  brand: "bg-tone-brand-accent",
  green: "bg-tone-green-accent",
  teal: "bg-tone-teal-accent",
  orange: "bg-tone-orange-accent",
  purple: "bg-tone-purple-accent",
  red: "bg-tone-red-accent",
};

/** Text color used by the sparkline (`currentColor`) for each tone. */
const sparkTone: Record<StatTone, string> = {
  brand: "text-tone-brand-accent",
  green: "text-tone-green-accent",
  teal: "text-tone-teal-accent",
  orange: "text-tone-orange-accent",
  purple: "text-tone-purple-accent",
  red: "text-tone-red-accent",
};

const deltaTone = {
  positive: "text-status-success-fg",
  negative: "text-status-danger-fg",
  neutral: "text-neutral-fg3",
} as const;

export type StatCardProps = {
  label: ReactNode;
  value: ReactNode;
  icon?: LucideIcon;
  /** Accent, icon badge and sparkline color. Defaults to brand. */
  tone?: StatTone;
  /** Signed change, e.g. "+20.1%" / "-0.4%". Auto-colors + shows a trend arrow. */
  delta?: string;
  /** Muted caption after the delta (e.g. "from last month"). */
  hint?: ReactNode;
  className?: string;
  /** Overrides the trend direction inferred from the `delta` sign. */
  trend?: StatTrend;
  /** Treat a downward trend as good (e.g. latency, error rate). */
  invertDelta?: boolean;
  /** Small chart rendered next to the value (about 96x32). Inherits the tone color. */
  sparkline?: ReactNode;
  /** Extra content under the delta row (progress bar, breakdown, link). */
  footer?: ReactNode;
  /** Renders shimmer placeholders instead of the value and delta. */
  loading?: boolean;
  /** Render the value in the mono font instead of tabular sans. */
  mono?: boolean;
  /** Kept for compatibility. Fluent KPI tiles do not move on hover; `true` only strengthens the border on hover. */
  lift?: boolean;
  /** Extra classes for the value element. */
  valueClassName?: string;
};

function inferTrend(delta: string | undefined): StatTrend | undefined {
  if (!delta) return undefined;
  const v = delta.trim();
  if (v.startsWith("-") || v.startsWith("\u2212")) return "down";
  if (/^[+]?0+([.,]0+)?%?$/.test(v)) return "neutral";
  return "up";
}

export function StatCard({
  label,
  value,
  icon: Icon,
  tone = "brand",
  delta,
  hint,
  className,
  trend,
  invertDelta = false,
  sparkline,
  footer,
  loading = false,
  mono = false,
  lift = true,
  valueClassName,
}: StatCardProps) {
  const direction = trend ?? inferTrend(delta);
  const sentiment =
    direction === "neutral" || !direction
      ? "neutral"
      : (direction === "up") !== invertDelta
        ? "positive"
        : "negative";
  const TrendIcon =
    direction === "down"
      ? ArrowDownRight
      : direction === "up"
        ? ArrowUpRight
        : ArrowRight;

  return (
    <Card
      data-tone={tone}
      className={cn(
        "overflow-hidden",
        lift && "hover:border-border-strong",
        className,
      )}
    >
      <span
        aria-hidden
        className={cn("absolute inset-x-0 top-0 h-[3px]", accentTone[tone])}
      />
      <div className="p-4 pt-[19px]">
        <div className="flex items-center gap-2.5">
          {Icon ? (
            <div
              aria-hidden
              className={cn(
                "flex size-9 shrink-0 items-center justify-center rounded-md",
                badgeTone[tone],
              )}
            >
              <Icon className="size-[18px]" strokeWidth={1.75} />
            </div>
          ) : null}
          <p className="min-w-0 truncate text-body text-neutral-fg2">{label}</p>
        </div>
        <div className="mt-3 flex items-end justify-between gap-3">
          {loading ? (
            <div className="my-1 h-7 w-24 skeleton-shimmer rounded-sm" />
          ) : (
            <p
              className={cn(
                "min-w-0 truncate metric text-title1 text-neutral-fg1",
                mono && "font-mono",
                valueClassName,
              )}
            >
              {value}
            </p>
          )}
          {sparkline && !loading ? (
            <div className={cn("mb-1 h-8 w-24 shrink-0", sparkTone[tone])}>
              {sparkline}
            </div>
          ) : null}
        </div>
        {loading && (delta || hint) ? (
          <div className="mt-2 h-4 w-32 skeleton-shimmer rounded-sm" />
        ) : delta || hint ? (
          <div className="mt-1 flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-1 text-caption">
            {delta ? (
              <span
                className={cn(
                  "inline-flex items-center gap-0.5 metric font-semibold",
                  deltaTone[sentiment],
                )}
              >
                <TrendIcon aria-hidden className="size-3.5" strokeWidth={2} />
                {delta}
              </span>
            ) : null}
            {hint ? (
              <span className="min-w-0 truncate text-neutral-fg3">{hint}</span>
            ) : null}
          </div>
        ) : null}
        {footer ? <div className="mt-3">{footer}</div> : null}
      </div>
    </Card>
  );
}
