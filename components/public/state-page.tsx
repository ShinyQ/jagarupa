import type * as React from "react";

import { BrandLockup } from "@/components/seller/brand-mark";
import { cn } from "@/lib/utils";

/*
  Public and fallback state grammar (spec 017, design 3.3): card-less and
  centered on the canvas, a 56px tinted icon tile, a Title 2, body copy and one
  primary action with an optional secondary. Plain markup without hooks so
  server pages and client error boundaries can both use it.
*/

export type StateTileTone = "brand" | "danger" | "teal" | "neutral";

const tileTone: Record<StateTileTone, string> = {
  brand: "bg-tone-brand-bg text-tone-brand-fg",
  danger: "bg-tone-red-bg text-tone-red-fg",
  teal: "bg-tone-teal-bg text-tone-teal-fg",
  neutral: "bg-neutral-bg3 text-neutral-fg2",
};

export function StateTile({
  icon: Icon,
  tone = "brand",
  children,
}: {
  icon?: React.ElementType;
  tone?: StateTileTone;
  children?: React.ReactNode;
}) {
  return (
    <div
      aria-hidden
      className={cn(
        "flex size-14 shrink-0 items-center justify-center rounded-lg [&_svg]:size-7 [&_svg]:stroke-[1.75]",
        tileTone[tone],
      )}
    >
      {children ?? (Icon ? <Icon /> : null)}
    </div>
  );
}

export function StatePanel({
  icon,
  visual,
  tone,
  eyebrow,
  title,
  children,
  actions,
  role,
  "aria-live": ariaLive,
  className,
}: {
  icon?: React.ElementType;
  /** Replaces the icon inside the tile (e.g. a spinner). */
  visual?: React.ReactNode;
  tone?: StateTileTone;
  eyebrow?: React.ReactNode;
  title?: React.ReactNode;
  children?: React.ReactNode;
  actions?: React.ReactNode;
  role?: React.AriaRole;
  "aria-live"?: "polite" | "assertive" | "off";
  className?: string;
}) {
  return (
    <div
      role={role}
      aria-live={ariaLive}
      className={cn(
        "mx-auto flex w-full max-w-md flex-col items-center text-center",
        className,
      )}
    >
      <StateTile icon={icon} tone={tone}>
        {visual}
      </StateTile>
      {eyebrow ? (
        <p className="mt-5 font-mono text-caption text-neutral-fg3 tabular-nums">
          {eyebrow}
        </p>
      ) : null}
      {title ? (
        <h1
          className={cn(
            "text-title2 break-words text-neutral-fg1",
            eyebrow ? "mt-1" : "mt-5",
          )}
        >
          {title}
        </h1>
      ) : null}
      {children ? (
        <div
          className={cn(
            "flex w-full flex-col gap-2 text-body break-words text-neutral-fg2",
            title ? "mt-2" : "mt-4",
          )}
        >
          {children}
        </div>
      ) : null}
      {actions ? (
        <div className="mt-8 flex w-full flex-col gap-2 sm:w-auto sm:flex-row sm:justify-center">
          {actions}
        </div>
      ) : null}
    </div>
  );
}

/** Full-page frame: lockup (and optional controls) on top, content centered. */
export function StatePage({
  topEnd,
  children,
}: {
  topEnd?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="flex min-h-dvh flex-col bg-canvas text-neutral-fg1">
      <header className="flex min-h-14 items-center justify-between gap-2 px-4 py-2 sm:px-6">
        <BrandLockup />
        {topEnd ? (
          <div className="flex items-center gap-1">{topEnd}</div>
        ) : null}
      </header>
      <main className="flex flex-1 items-center justify-center px-4 pt-6 pb-16 sm:px-6">
        {children}
      </main>
    </div>
  );
}
