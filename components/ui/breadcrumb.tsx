import * as React from "react";

import { ChevronRight } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/*
  JagaRupa breadcrumb: muted links that darken and underline on hover, lucide
  chevron separators, and the current page in semibold espresso.
*/
export type BreadcrumbItem = {
  label: string;
  href?: string;
};

export type BreadcrumbProps = {
  items: BreadcrumbItem[];
  className?: string;
};

export function Breadcrumb({ items, className }: BreadcrumbProps) {
  return (
    <nav
      aria-label="Breadcrumb"
      className={cn(
        "flex min-w-0 flex-wrap items-center gap-1 text-body",
        className,
      )}
    >
      {items.map((item, i) => (
        <React.Fragment key={i}>
          {i > 0 && (
            <ChevronRight
              aria-hidden
              strokeWidth={ICON_STROKE}
              className="size-4 shrink-0 text-neutral-fg3"
            />
          )}
          {item.href && i < items.length - 1 ? (
            <a
              href={item.href}
              className="truncate rounded-xs px-1 py-0.5 text-neutral-fg2 underline-offset-4 focus-ring transition-colors duration-150 ease-jr hover:text-neutral-fg1 hover:underline"
            >
              {item.label}
            </a>
          ) : (
            <span
              className={cn(
                "truncate px-1",
                i === items.length - 1
                  ? "font-semibold text-neutral-fg1"
                  : "text-neutral-fg2",
              )}
              aria-current={i === items.length - 1 ? "page" : undefined}
            >
              {item.label}
            </span>
          )}
        </React.Fragment>
      ))}
    </nav>
  );
}
