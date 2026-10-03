import type { ReactNode } from "react";

import {
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  type LucideIcon,
} from "lucide-react";

import { Card } from "@/components/ui/card";
import { cn } from "@/lib/utils";
import { ICON_STROKE, ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

/**
 * StatCard: JagaRupa KPI tile shared by the seller home, ops dashboards and
 * health overviews. Two looks:
 * - `default`: white card with a caption label, an optional tinted icon
 *   badge, a Bricolage Title1 tabular value, then an arrow + colored delta,
 *   hint, optional sparkline and footer.
 * - `block`: the whole tile is a solid color block picked by `tone` (clay,
 *   teal, espresso...) with white text, for hero numbers such as credits or
 *   the brand score.
 * Pure flat: no gradients, glows or hover movement.
 */

export type StatTone =
  | "brand"
  | "clay"
  | "green"
  | "teal"
  | "espresso"
  | "orange"
  | "purple"
  | "red";
export type StatTrend = "up" | "down" | "neutral";
export type StatCardVariant = "default" | "block";

/** Tinted badge: tone fg on tone bg is an AA pair in both themes. */
const badgeTone: Record<StatTone, string> = {
  brand: "bg-tone-brand-bg text-tone-brand-fg",
  clay: "bg-tone-brand-bg text-tone-brand-fg",
  green: "bg-tone-green-bg text-tone-green-fg",
  teal: "bg-tone-teal-bg text-tone-teal-fg",
  espresso: "bg-neutral-bg3 text-neutral-fg1",
  orange: "bg-tone-orange-bg text-tone-orange-fg",
  purple: "bg-tone-purple-bg text-tone-purple-fg",
  red: "bg-tone-red-bg text-tone-red-fg",
};

/** Text color used by the sparkline (`currentColor`) for each tone. */
const sparkTone: Record<StatTone, string> = {
  brand: "text-tone-brand-accent",
  clay: "text-tone-brand-accent",
  green: "text-tone-green-accent",
  teal: "text-tone-teal-accent",
  espresso: "text-neutral-fg2",
  orange: "text-tone-orange-accent",
  purple: "text-tone-purple-accent",
  red: "text-tone-red-accent",
};

/**
 * Solid fills for the `block` look. Every fill carries white text at AA or
 * better and keeps the same fill in dark mode (color blocks do not invert).
 */
const blockTone: Record<StatTone, string> = {
  brand: "bg-clay-500",
  clay: "bg-clay-500",
  green: "bg-teal-500",
  teal: "bg-teal-500",
  espresso: "bg-espresso dark:bg-espresso-600",
  orange: "bg-clay-700",
  purple: "bg-espresso-500",
  red: "bg-crimson",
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
  /** Icon badge and sparkline color, or the fill of a `block` tile. Defaults to brand. */
  tone?: StatTone;
  /** `block` turns the whole tile into a solid `tone` color block with white text. */
  variant?: StatCardVariant;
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
  /** Render the value in the mono font instead of tabular display. */
  mono?: boolean;
  /** Kept for compatibility. Tiles never move on hover; `true` only strengthens the border on hover (default look). */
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
  variant = "default",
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
  const block = variant === "block";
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
  const shimmer = block
    ? "shimmer rounded-md bg-white/20"
    : "shimmer rounded-md bg-neutral-bg4";

  return (
    <Card
      data-tone={tone}
      data-variant={variant}
      className={cn(
        "overflow-hidden",
        block
          ? cn("border-transparent text-white", blockTone[tone])
          : lift && "hover:border-border-strong",
        className,
      )}
    >
      <div className="p-4 md:p-5">
        <div className="flex items-center gap-2.5">
          {Icon ? (
            <div
              aria-hidden
              className={cn(
                "flex size-9 shrink-0 items-center justify-center rounded-md",
                block ? "bg-white/15 text-white" : badgeTone[tone],
              )}
            >
              <Icon className="size-[18px]" strokeWidth={ICON_STROKE} />
            </div>
          ) : null}
          <p
            className={cn(
              "min-w-0 truncate text-caption",
              block ? "text-white/85" : "text-neutral-fg3",
            )}
          >
            {label}
          </p>
        </div>
        <div className="mt-3 flex items-end justify-between gap-3">
          {loading ? (
            <div className={cn("my-1 h-8 w-24", shimmer)} />
          ) : (
            <p
              className={cn(
                "min-w-0 truncate font-display metric text-title1",
                block ? "text-white" : "text-neutral-fg1",
                mono && "font-mono",
                valueClassName,
              )}
            >
              {value}
            </p>
          )}
          {sparkline && !loading ? (
            <div
              className={cn(
                "mb-1 h-8 w-24 shrink-0",
                block ? "text-white" : sparkTone[tone],
              )}
            >
              {sparkline}
            </div>
          ) : null}
        </div>
        {loading && (delta || hint) ? (
          <div className={cn("mt-2 h-4 w-32", shimmer)} />
        ) : delta || hint ? (
          <div className="mt-1 flex min-w-0 flex-wrap items-center gap-x-1.5 gap-y-1 text-caption">
            {delta ? (
              <span
                className={cn(
                  "inline-flex items-center gap-0.5 metric font-semibold",
                  block ? "text-white" : deltaTone[sentiment],
                )}
              >
                <TrendIcon aria-hidden className="size-3.5" strokeWidth={ICON_STROKE_BOLD} />
                {delta}
              </span>
            ) : null}
            {hint ? (
              <span
                className={cn(
                  "min-w-0 truncate",
                  block ? "text-white/85" : "text-neutral-fg3",
                )}
              >
                {hint}
              </span>
            ) : null}
          </div>
        ) : null}
        {footer ? <div className="mt-3">{footer}</div> : null}
      </div>
    </Card>
  );
}
