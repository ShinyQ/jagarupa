"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useTranslations } from "next-intl";

import { CommandPaletteTrigger } from "@/components/layout/command-palette-trigger";
import { LanguageToggle } from "@/components/layout/language-toggle";
import { NotificationBell } from "@/components/layout/notification-bell";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { AccountMenu } from "@/components/seller/account-menu";
import { BrandLockup } from "@/components/seller/brand-mark";
import {
  HOME_HREF,
  isSellerNavActive,
  SELLER_MENU,
} from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";
import { ICON_STROKE, ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

/**
 * Seller espresso rail (spec 017), shown from md up: brand and bell, the clay
 * Create button and the other destinations, then search, preferences and the
 * shop block that opens the Akun menu. Stays mounted below md (hidden) so the
 * Ctrl/Cmd+K shortcut keeps working.
 */
export function AppSidebar({
  tenantName,
  demo,
  showOps,
}: {
  tenantName: string;
  demo: boolean;
  showOps: boolean;
}) {
  const t = useTranslations("common.nav");
  const tc = useTranslations("common");
  const pathname = usePathname() ?? "";
  const create = SELLER_MENU.find((item) => item.primary);
  const destinations = SELLER_MENU.filter((item) => !item.primary);
  const createActive = create ? isSellerNavActive(pathname, create) : false;

  return (
    <div className="flex h-full w-[232px] flex-col gap-4 bg-nav-bg px-3 pt-4 pb-3 text-nav-fg">
      <div className="flex items-center gap-1">
        <Link
          href={HOME_HREF}
          aria-label={tc("appName")}
          className="flex min-h-11 min-w-0 flex-1 items-center rounded-md px-1 text-nav-active-fg outline-hidden focus-ring"
        >
          <BrandLockup />
        </Link>
        <NotificationBell tone="rail" placement="right-start" />
      </div>

      <nav
        aria-label={t("label")}
        className="-mx-1 flex min-h-0 flex-1 scrollbar-thin flex-col gap-4 overflow-y-auto px-1 py-1"
      >
        {create ? (
          <Link
            href={create.href}
            aria-current={createActive ? "page" : undefined}
            className={cn(
              "flex h-12 shrink-0 items-center justify-center gap-2 rounded-md bg-primary px-4 text-body font-semibold text-primary-foreground outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-primary-hover active:bg-primary-pressed motion-reduce:transition-none",
              createActive && "bg-primary-pressed",
            )}
          >
            <create.icon aria-hidden strokeWidth={ICON_STROKE_BOLD} className="size-5" />
            {t(create.labelKey)}
          </Link>
        ) : null}
        <ul className="flex flex-col gap-1">
          {destinations.map((item) => {
            const Icon = item.icon;
            const active = isSellerNavActive(pathname, item);
            return (
              <li key={item.id}>
                <Link
                  href={item.href}
                  aria-current={active ? "page" : undefined}
                  className={cn(
                    "relative flex h-11 w-full items-center gap-3 rounded-md px-3 text-body outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none",
                    active
                      ? "bg-nav-active-bg font-semibold text-nav-active-fg"
                      : "text-nav-fg hover:bg-nav-hover-bg hover:text-nav-active-fg active:bg-nav-pressed-bg",
                  )}
                >
                  {active ? (
                    <span
                      aria-hidden
                      className="absolute inset-y-2 left-0 w-[3px] rounded-full bg-nav-active-bar"
                    />
                  ) : null}
                  <Icon
                    aria-hidden
                    strokeWidth={ICON_STROKE}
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

      <div className="flex flex-col gap-2 border-t border-nav-border pt-3">
        <CommandPaletteTrigger />
        <div className="flex items-center justify-between gap-2 px-1">
          <LanguageToggle appearance="rail" />
          <ThemeToggle appearance="rail" />
        </div>
        <AccountMenu
          tenantName={tenantName}
          demo={demo}
          showOps={showOps}
          variant="rail"
        />
      </div>
    </div>
  );
}
