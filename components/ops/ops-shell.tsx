import type { ReactNode } from "react";

import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { LogOut } from "lucide-react";

import { LanguageToggle } from "@/components/layout/language-toggle";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { OpsNav } from "@/components/ops/ops-nav";
import { BrandMark } from "@/components/seller/brand-mark";
import { Button } from "@/components/ui/button";
import { signOutAction } from "@/lib/actions/auth/auth.actions";
import { OPS_HEALTH_HREF } from "@/lib/nav/ops-menu";

/**
 * Desktop operator frame (013 T078): app bar with the operator label and
 * the operator sections (health, audit), no tenant switcher and no seller
 * navigation. The canvas scrolls on its own.
 */
export async function OpsShell({
  email,
  children,
}: {
  email: string | null;
  children: ReactNode;
}) {
  const t = await getTranslations("ops.shell");
  const tc = await getTranslations("common");
  return (
    <div className="flex h-dvh flex-col overflow-hidden bg-canvas">
      <a
        href="#ops-content"
        className="sr-only z-50 rounded-md bg-card px-3 py-2 text-body focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus-ring"
      >
        {tc("skipToContent")}
      </a>
      <header className="flex h-14 shrink-0 items-center gap-2 bg-appbar-bg px-2 text-appbar-fg sm:px-4">
        <Link
          href={OPS_HEALTH_HREF}
          className="flex min-h-11 min-w-0 items-center gap-2 rounded-md px-1 outline-hidden focus-ring-appbar"
        >
          <BrandMark className="rounded-md border border-appbar-fg/40" />
          <span className="text-subtitle font-semibold">{t("title")}</span>
        </Link>
        <OpsNav />
        <p className="min-w-0 flex-1 truncate text-caption">{email ?? ""}</p>
        <LanguageToggle appearance="appbar" />
        <ThemeToggle />
        <form action={signOutAction}>
          <Button
            type="submit"
            variant="transparent"
            className="min-h-11 text-appbar-fg hover:text-appbar-fg"
            aria-label={tc("signOut")}
          >
            <LogOut aria-hidden />
            <span className="hidden sm:inline">{tc("signOut")}</span>
          </Button>
        </form>
      </header>
      <main
        id="ops-content"
        className="min-h-0 min-w-0 flex-1 scrollbar-thin overflow-y-auto overscroll-none bg-canvas pb-8"
      >
        {children}
      </main>
    </div>
  );
}
