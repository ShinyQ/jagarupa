"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { isSellerNavActive, SELLER_MENU } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";

/** Mobile bottom navigation (FR-028), hidden from the md breakpoint up. */
export function BottomNav() {
  const t = useTranslations("common.nav");
  const pathname = usePathname();

  return (
    <nav
      aria-label={t("label")}
      className="fixed inset-x-0 bottom-0 z-30 border-t border-nav-border bg-nav-bg pb-[env(safe-area-inset-bottom)] md:hidden"
    >
      <ul className="mx-auto flex max-w-lg">
        {SELLER_MENU.map((item) => {
          const Icon = item.icon;
          const active = isSellerNavActive(pathname, item);
          return (
            <li key={item.id} className="flex-1">
              <Link
                href={item.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "flex min-h-14 flex-col items-center justify-center gap-0.5 px-2 text-caption outline-hidden focus-ring transition-colors duration-150 ease-fluent motion-reduce:transition-none",
                  active
                    ? "font-semibold text-nav-active-fg"
                    : "text-nav-fg hover:bg-nav-hover-bg active:bg-nav-pressed-bg",
                )}
              >
                <Icon aria-hidden strokeWidth={1.5} className="size-6" />
                <span>{t(item.labelKey)}</span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
