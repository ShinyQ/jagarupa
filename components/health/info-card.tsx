import type { ReactNode } from "react";

import { cn } from "@/lib/utils";

/** Flat health card: title, headline value, caption and an optional breakdown. */
export function InfoCard({
  title,
  value,
  caption,
  tone = "neutral",
  children,
  className,
}: {
  title: ReactNode;
  value: ReactNode;
  caption?: ReactNode;
  /** `danger` only for failures, `success` only for success (brand guidelines). */
  tone?: "neutral" | "danger" | "success";
  children?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex min-w-0 flex-col gap-2 rounded-lg border border-neutral-stroke2 bg-card p-4 md:p-5",
        className,
      )}
    >
      <h3 className="text-caption font-semibold text-neutral-fg2">{title}</h3>
      <p
        className={cn(
          "font-display text-title2 metric tabular-nums",
          tone === "danger"
            ? "text-status-danger-fg"
            : tone === "success"
              ? "text-status-success-fg"
              : "text-neutral-fg1",
        )}
      >
        {value}
      </p>
      {caption ? (
        <div className="text-caption text-neutral-fg3">{caption}</div>
      ) : null}
      {children ? <div className="mt-1">{children}</div> : null}
    </div>
  );
}

/** Label and value rows under an InfoCard. */
export function BreakdownList({
  rows,
}: {
  rows: { key: string; label: ReactNode; value: ReactNode }[];
}) {
  if (rows.length === 0) return null;
  return (
    <dl className="flex flex-col divide-y divide-neutral-stroke2">
      {rows.map((row) => (
        <div
          key={row.key}
          className="flex items-baseline justify-between gap-3 py-1.5"
        >
          <dt className="min-w-0 text-caption text-neutral-fg2">{row.label}</dt>
          <dd className="shrink-0 text-caption font-semibold text-neutral-fg1 tabular-nums">
            {row.value}
          </dd>
        </div>
      ))}
    </dl>
  );
}
