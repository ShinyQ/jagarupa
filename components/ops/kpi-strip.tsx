import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

export type KpiTone = "neutral" | "good" | "bad";

export type KpiItem = {
  id: string;
  label: ReactNode;
  /** Formatted headline value. Ignored when `muted` is set. */
  value?: ReactNode;
  /** Muted state text (for example "Not enough data"); replaces the number. */
  muted?: ReactNode;
  /** Small meta line under the value: n, delta, target. */
  meta?: ReactNode;
  tone?: KpiTone;
  /** Daily values, oldest first; a tiny sparkline shows when there are 2+ points. */
  spark?: (number | null)[];
};

const valueTone: Record<KpiTone, string> = {
  neutral: "text-neutral-fg1",
  good: "text-status-success-fg",
  bad: "text-status-danger-fg",
};

/**
 * Dense KPI strip of the ops register: 2 tiles per row on phones, 5 from lg,
 * 120px tall. Small label, Bricolage number, an optional sparkline and a
 * small meta line. Thin data reads as a muted state instead of a big 0%.
 */
export function KpiStrip({
  items,
  className,
  "aria-label": ariaLabel,
}: {
  items: KpiItem[];
  className?: string;
  "aria-label"?: string;
}) {
  return (
    <ul
      aria-label={ariaLabel}
      className={cn("grid grid-cols-2 gap-2 lg:grid-cols-5", className)}
    >
      {items.map((item, index) => {
        const lastOdd = index === items.length - 1 && items.length % 2 === 1;
        return (
          <li
            key={item.id}
            className={cn(
              "flex min-h-[104px] min-w-0 flex-col justify-between gap-1.5 rounded-lg border border-neutral-stroke2 bg-card px-3 py-2.5 lg:h-[120px] lg:px-4 lg:py-3",
              lastOdd && "col-span-2 lg:col-span-1",
            )}
          >
            <p className="line-clamp-2 text-caption font-semibold text-neutral-fg2">
              {item.label}
            </p>
            <div className="flex min-w-0 items-end justify-between gap-2">
              {item.muted ? (
                <p className="min-w-0 text-dense font-semibold text-neutral-fg3">
                  {item.muted}
                </p>
              ) : (
                <p
                  className={cn(
                    "min-w-0 truncate font-display text-title2 leading-none metric",
                    valueTone[item.tone ?? "neutral"],
                  )}
                >
                  {item.value}
                </p>
              )}
              {item.spark ? <Sparkline values={item.spark} /> : null}
            </div>
            {item.meta ? (
              <p className="line-clamp-2 text-caption text-neutral-fg3 metric">
                {item.meta}
              </p>
            ) : (
              <span aria-hidden className="h-4" />
            )}
          </li>
        );
      })}
    </ul>
  );
}

/** 56x18 polyline of daily values; gaps (null) are skipped. Decorative. */
export function Sparkline({
  values,
  className,
}: {
  values: (number | null)[];
  className?: string;
}) {
  const points = values
    .map((v, i) => (v === null || !Number.isFinite(v) ? null : { i, v }))
    .filter((p): p is { i: number; v: number } => p !== null);
  if (points.length < 2) return null;
  const w = 56;
  const h = 18;
  const min = Math.min(...points.map((p) => p.v));
  const max = Math.max(...points.map((p) => p.v));
  const span = max - min || 1;
  const last = Math.max(1, values.length - 1);
  const d = points
    .map(
      (p) =>
        `${((p.i / last) * w).toFixed(1)},${(h - 1 - ((p.v - min) / span) * (h - 2)).toFixed(1)}`,
    )
    .join(" ");
  return (
    <svg
      aria-hidden
      width={w}
      height={h}
      viewBox={`0 0 ${w} ${h}`}
      className={cn("shrink-0 text-teal-500", className)}
    >
      <polyline
        points={d}
        fill="none"
        stroke="currentColor"
        strokeWidth={1.5}
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
