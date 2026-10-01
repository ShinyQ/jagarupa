import type { ReactNode } from "react";

import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { LanguageToggle } from "@/components/layout/language-toggle";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { BrandMark } from "@/components/seller/brand-mark";
import { Button } from "@/components/ui/button";
import { signOutAction } from "@/lib/actions/auth/auth.actions";
import { OPS_EVAL_HREF } from "@/lib/nav/ops-menu";

import { OpsNav } from "./ops-nav";

/**
 * Desktop-first operator frame for the 016 eval and trace pages: app bar with
 * brand, area name and preferences, then a tab row. 013 later owns a shared
 * `(ops)/ops/layout.tsx`; this shell stays scoped to eval and traces.
 */
export async function OpsShell({
  hasTenant,
  children,
}: {
  hasTenant: boolean;
  children: ReactNode;
}) {
  const t = await getTranslations("eval.shell");
  const tc = await getTranslations("common");
  return (
    <div className="flex min-h-dvh flex-col bg-canvas">
      <a
        href="#main-content"
        className="sr-only z-50 rounded-md bg-card px-3 py-2 text-body focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus-ring"
      >
        {tc("skipToContent")}
      </a>
      <header className="flex h-14 shrink-0 items-center gap-2 bg-appbar-bg px-2 text-appbar-fg sm:px-4">
        <Link
          href={OPS_EVAL_HREF}
          className="flex min-h-11 min-w-0 items-center gap-2 rounded-md px-1 outline-hidden focus-ring-appbar"
        >
          <BrandMark className="rounded-md border border-appbar-fg/40" />
          <span className="text-subtitle font-semibold">{t("title")}</span>
        </Link>
        <span aria-hidden className="hidden h-6 w-px bg-appbar-fg/40 sm:block" />
        <p className="hidden min-w-0 flex-1 truncate text-body sm:block">
          {t("subtitle")}
        </p>
        <span className="flex-1 sm:hidden" />
        {hasTenant ? (
          <Link
            href="/app"
            className="hidden min-h-11 items-center rounded-md px-2 text-body font-semibold outline-hidden focus-ring-appbar hover:underline md:flex"
          >
            {t("backToApp")}
          </Link>
        ) : null}
        <LanguageToggle appearance="appbar" />
        <ThemeToggle />
        <form action={signOutAction}>
          <Button
            type="submit"
            variant="transparent"
            size="sm"
            className="min-h-11 text-appbar-fg hover:text-appbar-fg"
          >
            {tc("signOut")}
          </Button>
        </form>
      </header>
      <OpsNav />
      <main id="main-content" className="min-w-0 flex-1 pb-10">
        {children}
      </main>
    </div>
  );
}
