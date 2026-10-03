import type { ReactNode } from "react";

import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { cn } from "@/lib/utils";

import { denseTarget } from "./dense";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/**
 * Compact page header of the ops register (design.md 3.2): an optional back
 * link, a Title3/Title2 heading with a quiet 20px icon, a one-line 14px muted
 * description, a meta row of status pills and right-aligned actions on wide
 * screens. Every ops page uses it so widths and rhythm match.
 */
export function OpsPageHeader({
  title,
  description,
  icon,
  back,
  meta,
  actions,
  className,
}: {
  title: ReactNode;
  description?: ReactNode;
  icon?: ReactNode;
  back?: { href: string; label: string };
  meta?: ReactNode;
  actions?: ReactNode;
  className?: string;
}) {
  return (
    <header
      className={cn(
        "mb-4 flex flex-col gap-1 border-b border-neutral-stroke2 pb-3",
        className,
      )}
    >
      {back ? (
        <Link
          href={back.href}
          className={cn(
            denseTarget,
            "-ml-1 inline-flex w-fit items-center gap-1 rounded-md px-1 text-dense font-semibold text-brand-foreground outline-hidden focus-ring hover:underline",
          )}
        >
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
          {back.label}
        </Link>
      ) : null}
      <div className="flex min-w-0 flex-col gap-2 lg:flex-row lg:items-center lg:justify-between lg:gap-6">
        <div className="min-w-0 flex-1">
          <div className="flex min-w-0 items-center gap-2">
            {icon ? (
              <span
                aria-hidden
                className="flex shrink-0 items-center text-brand-foreground [&_svg]:size-5 [&_svg]:[stroke-width:1.75]"
              >
                {icon}
              </span>
            ) : null}
            <h1 className="min-w-0 text-title3 text-balance break-words text-foreground md:text-title2">
              {title}
            </h1>
          </div>
          {description ? (
            <p className="mt-0.5 line-clamp-2 max-w-4xl text-dense text-pretty text-neutral-fg3">
              {description}
            </p>
          ) : null}
          {meta ? (
            <div className="mt-2 flex flex-wrap items-center gap-1.5">
              {meta}
            </div>
          ) : null}
        </div>
        {actions ? (
          <div className="flex min-w-0 shrink-0 flex-wrap items-center gap-2 lg:justify-end">
            {actions}
          </div>
        ) : null}
      </div>
    </header>
  );
}
