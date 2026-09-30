import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { CommandPaletteTrigger } from "@/components/layout/command-palette-trigger";
import { LanguageToggle } from "@/components/layout/language-toggle";
import { NotificationBell } from "@/components/layout/notification-bell";
import { ThemeToggle } from "@/components/layout/theme-toggle";

import { BrandMark } from "./brand-mark";

/** Seller top bar: brand, active shop name, demo marker, notifications, language and theme. */
export async function SellerHeader({
  tenantName,
  demo,
}: {
  tenantName: string;
  demo: boolean;
}) {
  const t = await getTranslations("common");
  return (
    <header className="flex h-14 shrink-0 items-center gap-2 bg-appbar-bg px-2 text-appbar-fg sm:px-4">
      <Link
        href="/app"
        className="flex min-h-11 min-w-0 items-center gap-2 rounded-md px-1 outline-hidden focus-ring-appbar"
      >
        <BrandMark className="border border-appbar-fg/40 rounded-md" />
        <span className="hidden text-subtitle font-semibold sm:inline">
          {t("appName")}
        </span>
      </Link>
      <span aria-hidden className="hidden h-6 w-px bg-appbar-fg/40 sm:block" />
      <p className="min-w-0 flex-1 truncate text-body font-semibold">
        {tenantName}
      </p>
      {demo ? (
        <span className="shrink-0 rounded-sm border border-appbar-fg/60 px-1.5 text-caption font-semibold">
          {t("demoBadge")}
        </span>
      ) : null}
      <CommandPaletteTrigger />
      <NotificationBell />
      <LanguageToggle appearance="appbar" />
      <ThemeToggle />
    </header>
  );
}
