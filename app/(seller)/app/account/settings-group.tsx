import type { ReactNode } from "react";

import Link from "next/link";

import { ChevronRight, type LucideIcon } from "lucide-react";

import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { cn } from "@/lib/utils";

/** Grouped settings list: a caption heading over one white card of rows. */
export function SettingsGroup({
  id,
  title,
  children,
}: {
  id: string;
  title?: string;
  children: ReactNode;
}) {
  return (
    <section
      id={id}
      aria-labelledby={title ? `${id}-title` : undefined}
      className="scroll-mt-6"
    >
      {title ? (
        <h2
          id={`${id}-title`}
          className="px-1 pb-2 text-caption font-semibold text-neutral-fg3"
        >
          {title}
        </h2>
      ) : null}
      <ul className="flex flex-col divide-y divide-neutral-stroke2 overflow-hidden rounded-lg border border-neutral-stroke2 bg-card">
        {children}
      </ul>
    </section>
  );
}

/** 36px sand tile holding a row icon. */
export function RowIcon({
  icon: Icon,
  tone = "neutral",
}: {
  icon: LucideIcon;
  tone?: "neutral" | "danger";
}) {
  return (
    <span
      aria-hidden
      className={cn(
        "flex size-9 shrink-0 items-center justify-center rounded-md",
        tone === "danger"
          ? "bg-status-danger-bg text-status-danger-fg"
          : "bg-neutral-bg3 text-neutral-fg1",
      )}
    >
      <Icon strokeWidth={ICON_STROKE} className="size-[18px]" />
    </span>
  );
}

function RowText({ label, hint }: { label: string; hint?: string }) {
  return (
    <span className="min-w-0 flex-1">
      <span className="block text-body font-semibold text-neutral-fg1">
        {label}
      </span>
      {hint ? (
        <span className="block text-caption text-neutral-fg3">{hint}</span>
      ) : null}
    </span>
  );
}

const rowClass =
  "flex min-h-14 w-full items-center gap-3 px-4 py-2 text-left outline-hidden focus-ring focus-visible:[outline-offset:-2px]! transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed motion-reduce:transition-none";

/** Navigation row: icon tile, label and hint, chevron. */
export function LinkRow({
  href,
  icon,
  label,
  hint,
}: {
  href: string;
  icon: LucideIcon;
  label: string;
  hint?: string;
}) {
  return (
    <li>
      <Link href={href} className={rowClass}>
        <RowIcon icon={icon} />
        <RowText label={label} hint={hint} />
        <ChevronRight
          aria-hidden
          strokeWidth={ICON_STROKE}
          className="size-4 shrink-0 text-neutral-fg3"
        />
      </Link>
    </li>
  );
}

/** Row with a trailing control (toggle) instead of a chevron. */
export function ControlRow({
  icon,
  label,
  hint,
  control,
}: {
  icon: LucideIcon;
  label: string;
  hint?: string;
  control: ReactNode;
}) {
  return (
    <li className="flex min-h-14 items-center gap-3 px-4 py-2">
      <RowIcon icon={icon} />
      <RowText label={label} hint={hint} />
      <span className="shrink-0">{control}</span>
    </li>
  );
}

export const settingsRowClass = rowClass;
