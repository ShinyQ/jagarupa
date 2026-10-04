import type { ReactNode } from "react";

import Link from "next/link";

import { ChevronLeft } from "lucide-react";

import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { cn } from "@/lib/utils";

/*
  JagaRupa page header, the one spec for every seller and ops page:

    back?        {href, label} quiet link above the title (detail pages).
    eyebrow?     quiet caption above the title.
    title        Bricolage, Title2 on phones and Title1 from md (`size`).
    description? muted Body line under the title.
    meta?        chips row under the description (NoticeChip, Badge, Tag).
    actions?     right-aligned beside the title, wrapping under it on phones.
    commandBar?  full-width toolbar row under the title (ops lists).
    compact?     phones only: Title3 title and no description below sm, so
                 task pages (Studio, wizards) start their content sooner.
    divider?     bottom hairline. Off by default.

  The next sibling always gets 20px (24px from md) of top margin, so pages
  never hand-tune the gap under the header.
*/
export type PageHeaderBack = {
  href: string;
  label: ReactNode;
};

export type PageHeaderProps = {
  title: ReactNode;
  /** Secondary line under the title (text-body, muted foreground). */
  description?: ReactNode;
  /** Quiet back link above the title. */
  back?: PageHeaderBack;
  /** Title ramp: `sm` Title3, `md` Title2 on phones and Title1 from md (default), `lg` Title1. */
  size?: "sm" | "md" | "lg";
  /** Phones: Title3 title and the description hidden below sm. */
  compact?: boolean;
  /**
   * Right-aligned actions beside the title. When `commandBar` is provided,
   * `actions` is ignored (legacy behaviour).
   */
  actions?: ReactNode;
  /** Command bar (for example a Toolbar). Full width under the title. */
  commandBar?: ReactNode;
  /** Quiet caption above the title. */
  eyebrow?: ReactNode;
  /** Leading 24px icon shown beside the title. */
  icon?: ReactNode;
  /** Chips row under the description (notices, badges, meta). */
  meta?: ReactNode;
  /** Bottom hairline. Defaults to false. */
  divider?: boolean;
  className?: string;
};

const titleSize = {
  sm: "text-title3",
  md: "text-title2 md:text-title1",
  lg: "text-title1",
} as const;

const compactTitleSize = {
  sm: "text-title3",
  md: "text-title3 sm:text-title2 md:text-title1",
  lg: "text-title3 sm:text-title1",
} as const;

export function PageHeader({
  title,
  description,
  back,
  size = "md",
  compact = false,
  actions,
  commandBar,
  eyebrow,
  icon,
  meta,
  divider = false,
  className,
}: PageHeaderProps) {
  const inlineActions = commandBar ? null : actions;
  const showEyebrow =
    eyebrow !== undefined && eyebrow !== null && eyebrow !== false;

  return (
    <header
      data-slot="page-header"
      className={cn(
        "flex flex-col [&+*]:mt-5 md:[&+*]:mt-6",
        !commandBar && divider && "pb-4 hairline-b",
        className,
      )}
    >
      {back ? (
        <Link
          href={back.href}
          className="-ml-1.5 mb-1 inline-flex min-h-11 w-fit items-center gap-1 rounded-md pr-2 pl-0.5 text-body font-semibold text-neutral-fg2 outline-hidden focus-ring transition-colors duration-150 ease-jr hover:text-neutral-fg1 motion-reduce:transition-none md:min-h-9"
        >
          <ChevronLeft aria-hidden strokeWidth={ICON_STROKE} className="size-5" />
          {back.label}
        </Link>
      ) : null}

      {showEyebrow ? (
        <p className="mb-1 text-caption text-neutral-fg3">{eyebrow}</p>
      ) : null}

      <div className="flex min-w-0 flex-col gap-3 sm:flex-row sm:items-start sm:justify-between sm:gap-4">
        <div className="flex min-w-0 flex-1 items-start gap-3">
          {icon ? (
            <span
              aria-hidden
              className="flex h-7 shrink-0 items-center text-brand-foreground md:h-9 [&_svg]:size-6 [&_svg]:[stroke-width:1.75]"
            >
              {icon}
            </span>
          ) : null}
          <div className="min-w-0 flex-1">
            {/* Template string, not cn(): tailwind-merge would drop the color. */}
            <h1
              className={`text-balance break-words text-foreground ${compact ? compactTitleSize[size] : titleSize[size]}`}
            >
              {title}
            </h1>
            {description ? (
              <p
                className={cn(
                  "mt-1 max-w-3xl text-body text-pretty text-neutral-fg3",
                  compact && "hidden sm:block",
                )}
              >
                {description}
              </p>
            ) : null}
            {meta ? (
              <div
                data-slot="page-meta"
                className="mt-2 flex flex-wrap items-center gap-2"
              >
                {meta}
              </div>
            ) : null}
          </div>
        </div>
        {inlineActions ? (
          <div
            data-slot="page-actions"
            className="flex min-w-0 shrink-0 flex-wrap items-center gap-2 sm:justify-end"
          >
            {inlineActions}
          </div>
        ) : null}
      </div>

      {commandBar ? (
        <div
          data-slot="page-command-bar"
          className={cn(
            "mt-4 flex min-h-11 min-w-0 flex-wrap items-center gap-1 py-1.5",
            divider && "hairline-b",
          )}
        >
          {commandBar}
        </div>
      ) : null}
    </header>
  );
}
