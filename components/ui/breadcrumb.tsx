import * as React from "react";

import { ChevronRight } from "lucide-react";

import { cn } from "@/lib/utils";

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
        "flex min-w-0 flex-wrap items-center gap-0.5 text-body",
        className,
      )}
    >
      {items.map((item, i) => (
        <React.Fragment key={i}>
          {i > 0 && (
            <ChevronRight
              aria-hidden
              strokeWidth={1.5}
              className="size-3.5 shrink-0 text-neutral-fg3"
            />
          )}
          {item.href && i < items.length - 1 ? (
            <a
              href={item.href}
              className="truncate rounded-sm px-1 text-neutral-fg2 focus-ring transition-colors duration-100 hover:bg-subtle-hover hover:text-neutral-fg1"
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
