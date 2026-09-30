"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { isSellerNavActive, SELLER_MENU } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";

/**
 * Fluent 2 NavDrawer with the seller destinations, shown from the md
 * breakpoint up (the bottom nav covers smaller widths).
 */
export function AppSidebar() {
  const t = useTranslations("common.nav");
  const pathname = usePathname();

  return (
    <nav
      aria-label={t("label")}
      className="flex h-full w-60 flex-col border-r border-nav-border bg-nav-bg px-2 py-3 text-nav-fg"
    >
      <ul className="flex flex-col gap-0.5">
        {SELLER_MENU.map((item) => {
          const Icon = item.icon;
          const active = isSellerNavActive(pathname, item);
          return (
            <li key={item.id}>
              <Link
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "relative flex h-11 w-full items-center gap-3 rounded-md px-3 text-body outline-hidden focus-ring transition-colors duration-150 ease-fluent motion-reduce:transition-none",
                  active
                    ? "nav-pill-surface font-semibold text-nav-active-fg"
                    : "text-nav-fg hover:bg-nav-hover-bg active:bg-nav-pressed-bg",
                )}
              >
                {active ? (
                  <span
                    aria-hidden
                    className="pointer-events-none absolute inset-y-0 left-0 my-auto h-5 w-1 nav-pill"
                  />
                ) : null}
                <Icon
                  aria-hidden
                  strokeWidth={1.5}
                  className={cn(
                    "size-5 shrink-0",
                    active ? "text-nav-active-fg" : "text-nav-icon",
                  )}
                />
                <span className="min-w-0 flex-1 truncate">
                  {t(item.labelKey)}
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
