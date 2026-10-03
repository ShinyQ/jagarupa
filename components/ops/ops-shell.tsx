import type { ReactNode } from "react";

import Link from "next/link";

import { getTranslations } from "next-intl/server";

import { BrandLockup, BrandMark } from "@/components/seller/brand-mark";
import { OPS_HOME_HREF } from "@/lib/nav/ops-menu";

import { OpsMobileMenu } from "./ops-mobile-menu";
import { OpsNav, OpsNavFooter } from "./ops-nav";

function OpsTag({ label }: { label: string }) {
  return (
    <span className="shrink-0 rounded-full bg-teal-500 px-2 py-0.5 text-[10px] leading-3 font-bold tracking-wide text-white">
      {label}
    </span>
  );
}

/**
 * Frame of the whole operator area (013 health, 016 eval and traces, 010
 * audit), rendered once by `app/(ops)/ops/layout.tsx`: the espresso rail with
 * the `OPS` tag from md up, a white header with a menu sheet below md, and a
 * dense content area that scrolls with the page.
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
    <div className="flex min-h-dvh bg-canvas">
      <a
        href="#main-content"
        className="sr-only z-50 rounded-md bg-card px-3 py-2 text-body focus-ring focus:not-sr-only focus:absolute focus:top-2 focus:left-2"
      >
        {tc("skipToContent")}
      </a>
      <aside className="sticky top-0 hidden h-dvh w-[232px] shrink-0 flex-col gap-4 bg-nav-bg px-3 pt-4 pb-3 text-nav-fg md:flex">
        <div className="flex flex-col gap-1 px-1">
          <Link
            href={OPS_HOME_HREF}
            aria-label={t("title")}
            className="flex min-h-11 items-center gap-2 rounded-md text-nav-active-fg outline-hidden focus-ring"
          >
            <BrandLockup />
            <OpsTag label={tc("shell.opsTag")} />
          </Link>
          <p className="truncate text-caption text-nav-section-fg">
            {t("subtitle")}
          </p>
        </div>
        <div className="-mx-1 min-h-0 flex-1 scrollbar-thin overflow-y-auto px-1 py-1">
          <OpsNav tone="rail" />
        </div>
        <OpsNavFooter tone="rail" hasTenant={hasTenant} />
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-14 shrink-0 items-center gap-2 border-b border-neutral-stroke2 bg-card pr-3 pl-1 text-foreground md:hidden dark:bg-canvas">
          <OpsMobileMenu hasTenant={hasTenant} />
          <Link
            href={OPS_HOME_HREF}
            aria-label={t("title")}
            className="flex min-h-11 min-w-0 items-center gap-2 rounded-md outline-hidden focus-ring"
          >
            <BrandMark />
            <OpsTag label={tc("shell.opsTag")} />
          </Link>
          <p className="min-w-0 flex-1 truncate text-subtitle font-semibold">
            {t("title")}
          </p>
        </header>
        <main id="main-content" className="min-w-0 flex-1 pb-10">
          {children}
        </main>
      </div>
    </div>
  );
}
