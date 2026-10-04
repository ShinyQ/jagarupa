import type * as React from "react";

import { BrandLockup } from "@/components/seller/brand-mark";
import { cn } from "@/lib/utils";

/*
  Public and fallback state grammar (spec 017, design 3.3). StatePanel is the
  in-shell state (a 56px tinted icon tile, a Title 2, body copy and one primary
  action with an optional secondary); StateSplit is the full-page variant on
  the login split. Plain markup without hooks so server pages and client error
  boundaries can both use them.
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

/** Clay-panel photo tile with a visible "Example" tag (demo imagery only). */
export function DemoTile({
  tag,
  children,
  className,
}: {
  tag: React.ReactNode;
  /** The image itself, filling the tile (next/image `fill` or a plain img). */
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "relative aspect-[4/5] overflow-hidden rounded-lg bg-clay-700 outline-1 -outline-offset-1 outline-login-panel-stroke",
        className,
      )}
    >
      {children}
      <span className="absolute top-1.5 left-1.5 rounded-full bg-espresso px-2 py-0.5 text-caption font-semibold text-white md:top-2.5 md:left-2.5">
        {tag}
      </span>
    </div>
  );
}

export const STATE_TILE_SRC = "/login/demo-1.webp";

/*
  Full-page state on the login split grammar (spec 017, design 3.3): the clay
  panel carries the lockup, one short message and one demo tile (top on
  mobile, left from md); the white side holds the title, body and one primary
  action with an optional secondary. The tile is a plain img so client error
  boundaries do not pull next/image into every route's first-load JS.
*/
export function StateSplit({
  message,
  tileTag,
  topEnd,
  eyebrow,
  title,
  children,
  actions,
  role,
}: {
  message: React.ReactNode;
  tileTag: React.ReactNode;
  topEnd?: React.ReactNode;
  eyebrow?: React.ReactNode;
  title: React.ReactNode;
  children?: React.ReactNode;
  actions?: React.ReactNode;
  role?: React.AriaRole;
}) {
  return (
    <div className="flex min-h-dvh flex-col bg-card text-neutral-fg1 md:flex-row">
      <section className="flex flex-col gap-5 bg-login-panel-bg px-5 pt-5 pb-6 text-login-panel-fg sm:px-8 md:w-[55%] md:shrink-0 md:gap-10 md:px-12 md:py-10 lg:px-16 lg:py-14">
        <BrandLockup
          className="text-login-panel-fg"
          markClassName="rounded-[9px] outline-1 outline-login-panel-stroke"
        />
        <div className="flex items-center gap-5 md:flex-1 md:flex-col md:items-start md:justify-center md:gap-8">
          <div className="min-w-0 flex-1 font-display text-title2 text-balance break-words md:max-w-xl md:flex-none md:text-title1 lg:text-large-title">
            {message}
          </div>
          <DemoTile tag={tileTag} className="w-24 shrink-0 md:w-60 lg:w-72">
            <img
              src={STATE_TILE_SRC}
              alt=""
              width={480}
              height={600}
              decoding="async"
              className="size-full object-cover"
            />
          </DemoTile>
        </div>
      </section>
      <div className="flex min-w-0 flex-1 flex-col bg-card">
        <div className="flex min-h-14 items-center justify-end gap-2 px-3 py-2">
          {topEnd}
        </div>
        <main className="flex flex-1 justify-center px-5 pt-2 pb-10 sm:px-8 md:items-center md:pt-0">
          <div role={role} className="w-full max-w-sm">
            {eyebrow ? (
              <p className="mb-1 font-mono text-caption text-neutral-fg3 tabular-nums">
                {eyebrow}
              </p>
            ) : null}
            <h1 className="text-title2 break-words text-neutral-fg1">{title}</h1>
            {children ? (
              <div className="mt-2 flex flex-col gap-2 text-body break-words text-neutral-fg2">
                {children}
              </div>
            ) : null}
            {actions ? (
              <div className="mt-8 flex flex-col gap-2">{actions}</div>
            ) : null}
          </div>
        </main>
      </div>
    </div>
  );
}
