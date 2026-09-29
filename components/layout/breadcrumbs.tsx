"use client";

import { Fragment, useMemo } from "react";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { ChevronRight } from "lucide-react";

import { type Crumb, resolveBreadcrumbs } from "@/lib/nav/breadcrumbs";
import { staticMenuItems } from "@/lib/nav/static-menu";
import { cn } from "@/lib/utils";

export type ShellBreadcrumbsProps = {
  items: Crumb[];
  className?: string;
  /** Hide every crumb except the current page below the `sm` breakpoint. */
  collapseOnMobile?: boolean;
};

/** Fluent small Breadcrumb: 24px items, chevron dividers, current item semibold. */
export function ShellBreadcrumbs({
  items,
  className,
  collapseOnMobile = false,
}: ShellBreadcrumbsProps) {
  if (items.length === 0) return null;
  return (
    <nav aria-label="Breadcrumb" className={cn("min-w-0", className)}>
      <ol className="flex min-w-0 items-center gap-0.5 text-caption">
        {items.map((item, i) => {
          const last = i === items.length - 1;
          return (
            <Fragment key={`${item.label}-${i}`}>
              {i > 0 ? (
                <li
                  aria-hidden
                  className={cn(
                    "flex shrink-0 text-neutral-fg3",
                    collapseOnMobile && "hidden sm:flex",
                  )}
                >
                  <ChevronRight strokeWidth={1.5} className="size-3" />
                </li>
              ) : null}
              <li
                className={cn(
                  "flex min-w-0",
                  last ? "truncate" : "shrink-0",
                  collapseOnMobile && !last && "hidden sm:flex",
                )}
              >
                {item.href && !last ? (
                  <Link
                    href={item.href}
                    className="inline-flex h-6 items-center rounded-sm px-1 text-neutral-fg2 outline-hidden focus-ring transition-colors duration-100 ease-fluent hover:bg-canvas-hover hover:text-foreground"
                  >
                    {item.label}
                  </Link>
                ) : (
                  <span
                    className={cn(
                      "inline-flex h-6 items-center px-1",
                      last
                        ? "min-w-0 truncate font-semibold text-foreground"
                        : "text-neutral-fg2",
                    )}
                    aria-current={last ? "page" : undefined}
                  >
                    <span className="truncate">{item.label}</span>
                  </span>
                )}
              </li>
            </Fragment>
          );
        })}
      </ol>
    </nav>
  );
}

/** Breadcrumbs derived from the current pathname and the static nav tree. */
export function PageBreadcrumbs({ className }: { className?: string }) {
  const pathname = usePathname();
  const items = useMemo(
    () => resolveBreadcrumbs(pathname ?? "/", staticMenuItems),
    [pathname],
  );
  return <ShellBreadcrumbs items={items} className={className} />;
}
