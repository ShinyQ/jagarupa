"use client";

import { useRef, useState, useTransition } from "react";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";

import { LogOut, Moon, Sun, UserRound } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";

import { applyTheme } from "@/components/layout/theme-toggle";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuRadioGroup,
  DropdownMenuRadioItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { signOutAction } from "@/lib/actions/auth/auth.actions";
import { setLocaleAction } from "@/lib/actions/preferences/preferences.actions";
import { isLocale, LOCALES } from "@/lib/i18n/locale";
import { OPS_ACCOUNT_ICON, OPS_EVAL_HREF } from "@/lib/nav/ops-menu";
import { ACCOUNT_HREF } from "@/lib/nav/seller-menu";
import { SETTINGS_MENU } from "@/lib/nav/settings-menu";

import { type AccountMenuProps, AccountMenuTrigger } from "./account-menu";
import { ShopAvatar } from "./shop-avatar";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export type AccountMenuPanelProps = AccountMenuProps & {
  defaultOpen?: boolean;
};

const itemClass = "min-h-11 gap-3 rounded-md px-3 [&_svg]:size-5";

/**
 * Akun menu (spec 017 IA), loaded on demand by `AccountMenu`: the account,
 * settings, rules and audit pages, language, theme, the operator link for
 * platform operators, and sign-out.
 */
export function AccountMenuPanel({
  tenantName,
  demo,
  showOps,
  variant,
  defaultOpen = false,
}: AccountMenuPanelProps) {
  const t = useTranslations("common");
  const tAccount = useTranslations("seller.account");
  const tEval = useTranslations("eval.nav");
  const rawLocale = useLocale();
  const router = useRouter();
  const pathname = usePathname() ?? "";
  const [, startTransition] = useTransition();
  const [isDark, setIsDark] = useState(
    () =>
      typeof document !== "undefined" &&
      document.documentElement.classList.contains("dark"),
  );
  const signOutRef = useRef<HTMLFormElement>(null);

  function onOpenChange(open: boolean) {
    if (open) setIsDark(document.documentElement.classList.contains("dark"));
  }

  function chooseLocale(next: string) {
    if (!isLocale(next) || next === rawLocale) return;
    startTransition(async () => {
      await setLocaleAction(next);
      router.refresh();
    });
  }

  return (
    <>
      <DropdownMenu defaultOpen={defaultOpen} onOpenChange={onOpenChange}>
        <DropdownMenuTrigger asChild>
          <AccountMenuTrigger
            tenantName={tenantName}
            demo={demo}
            variant={variant}
          />
        </DropdownMenuTrigger>
        <DropdownMenuContent
          aria-label={t("nav.accountMenu")}
          side={variant === "avatar" ? "bottom" : "top"}
          align={variant === "avatar" ? "end" : "start"}
          sideOffset={variant === "avatar" ? 4 : 8}
          avoidCollisions
          collisionPadding={8}
          className="max-h-(--radix-dropdown-menu-content-available-height) w-72 scrollbar-thin overflow-y-auto rounded-lg p-2"
        >
          <DropdownMenuLabel className="flex items-center gap-3 px-3 pt-1 pb-2">
            <ShopAvatar name={tenantName} />
            <span className="flex min-w-0 flex-col">
              <span className="truncate text-body font-semibold text-neutral-fg1">
                {tenantName}
              </span>
              <span className="truncate text-caption font-normal text-neutral-fg3">
                {demo ? t("demoBadge") : t("nav.shop")}
              </span>
            </span>
          </DropdownMenuLabel>
          <DropdownMenuSeparator />
          <DropdownMenuItem asChild className={itemClass}>
            <Link
              href={ACCOUNT_HREF}
              aria-current={pathname === ACCOUNT_HREF ? "page" : undefined}
            >
              <UserRound aria-hidden strokeWidth={ICON_STROKE} />
              {t("nav.account")}
            </Link>
          </DropdownMenuItem>
          {SETTINGS_MENU.map((item) => (
            <DropdownMenuItem key={item.id} asChild className={itemClass}>
              <Link
                href={item.href}
                aria-current={pathname === item.href ? "page" : undefined}
              >
                <item.icon aria-hidden strokeWidth={ICON_STROKE} />
                {tAccount(item.labelKey)}
              </Link>
            </DropdownMenuItem>
          ))}
          {showOps ? (
            <DropdownMenuItem asChild className={itemClass}>
              <Link href={OPS_EVAL_HREF}>
                <OPS_ACCOUNT_ICON aria-hidden strokeWidth={ICON_STROKE} />
                {tEval("accountLink")}
              </Link>
            </DropdownMenuItem>
          ) : null}
          <DropdownMenuSeparator />
          <DropdownMenuLabel className="px-3">
            {t("language.label")}
          </DropdownMenuLabel>
          <DropdownMenuRadioGroup
            value={rawLocale}
            onValueChange={chooseLocale}
          >
            {LOCALES.map((option) => (
              <DropdownMenuRadioItem
                key={option}
                value={option}
                lang={option}
                className="min-h-11 rounded-md pl-9"
              >
                {t(`language.${option}`)}
              </DropdownMenuRadioItem>
            ))}
          </DropdownMenuRadioGroup>
          <DropdownMenuItem
            className={itemClass}
            onSelect={() => applyTheme(isDark ? "light" : "dark")}
          >
            {isDark ? (
              <Sun aria-hidden strokeWidth={ICON_STROKE} />
            ) : (
              <Moon aria-hidden strokeWidth={ICON_STROKE} />
            )}
            {isDark ? t("theme.toLight") : t("theme.toDark")}
          </DropdownMenuItem>
          <DropdownMenuSeparator />
          <DropdownMenuItem
            className={itemClass}
            onSelect={(event) => {
              event.preventDefault();
              signOutRef.current?.requestSubmit();
            }}
          >
            <LogOut aria-hidden strokeWidth={ICON_STROKE} />
            {t("signOut")}
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <form ref={signOutRef} action={signOutAction} hidden />
    </>
  );
}
