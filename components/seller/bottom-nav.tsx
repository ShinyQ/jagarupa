"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useTranslations } from "next-intl";

import {
  isBottomNavHidden,
  isSellerNavActive,
  SELLER_MENU,
} from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";
import { ICON_STROKE, ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

/**
 * Mobile bottom navigation (FR-028, spec 017), hidden from md up: five slots
 * with the clay Create square raised in the center. The bar stays 56px tall;
 * sticky page action bars use the `bottom-above-nav` utility to clear it.
 * On the Studio wizard the nav steps aside and leaves a
 * `[data-bottom-nav="hidden"]` marker, which drops `--bottom-nav-offset` to 0
 * (globals.css) so the step bar sits on the bottom edge.
 */
export function BottomNav() {
  const t = useTranslations("common.nav");
  const pathname = usePathname() ?? "";

  if (isBottomNavHidden(pathname)) {
    return <span hidden data-bottom-nav="hidden" />;
  }

  return (
    <nav
      aria-label={t("label")}
      className="fixed inset-x-0 bottom-0 z-30 border-t border-neutral-stroke2 bg-card pb-[env(safe-area-inset-bottom)] md:hidden"
    >
      <ul className="mx-auto flex h-14 max-w-lg items-stretch px-1">
        {SELLER_MENU.map((item) => {
          const Icon = item.icon;
          const active = isSellerNavActive(pathname, item);
          if (item.primary) {
            return (
              <li key={item.id} className="flex flex-1 justify-center">
                <Link
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className="group -mt-4 flex min-w-16 flex-col items-center rounded-lg outline-hidden focus-ring"
                >
                  <span
                    className={cn(
                      "flex size-14 items-center justify-center rounded-2xl border-4 border-card bg-primary text-primary-foreground transition-colors duration-150 ease-jr group-hover:bg-primary-hover group-active:bg-primary-pressed motion-reduce:transition-none",
                      active && "bg-primary-pressed",
                    )}
                  >
                    <Icon aria-hidden strokeWidth={ICON_STROKE_BOLD} className="size-6" />
                  </span>
                  <span
                    className={cn(
                      "text-caption font-semibold",
                      active ? "text-primary" : "text-neutral-fg2",
                    )}
                  >
                    {t("create")}
                  </span>
                </Link>
              </li>
            );
          }
          return (
            <li key={item.id} className="flex flex-1">
              <Link
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "group flex min-h-11 w-full flex-col items-center justify-center gap-0.5 rounded-md text-caption font-semibold outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none",
                  active
                    ? "text-primary"
                    : "text-neutral-fg3 hover:text-neutral-fg1",
                )}
              >
                <span
                  className={cn(
                    "flex h-8 w-14 items-center justify-center rounded-full transition-colors duration-150 ease-jr motion-reduce:transition-none",
                    active
                      ? "bg-brand-subtle text-brand-subtle-foreground"
                      : "group-hover:bg-subtle-hover",
                  )}
                >
                  <Icon
                    aria-hidden
                    strokeWidth={ICON_STROKE}
                    className="size-[22px]"
                  />
                </span>
                <span className="max-w-full truncate px-0.5">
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
