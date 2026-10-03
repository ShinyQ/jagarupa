import type { ReactNode } from "react";

import { getTranslations } from "next-intl/server";

import { AppSidebar } from "@/components/layout/sidebar";
import { BottomNav } from "@/components/seller/bottom-nav";
import { SellerHeader } from "@/components/seller/seller-header";

/**
 * Seller surface frame (spec 017): slim white header (sticky) and bottom
 * navigation below md, espresso rail (sticky, full height) from md up. The
 * document scrolls, not an inner container, so phone URL bars collapse,
 * pull-to-refresh works and `position: sticky` resolves against the viewport.
 */
export async function AppShell({
  tenantName,
  demo,
  showOps,
  children,
}: {
  tenantName: string;
  demo: boolean;
  /** Platform operator: the Akun menu links to the operator area. */
  showOps: boolean;
  children: ReactNode;
}) {
  const t = await getTranslations("common");
  return (
    <div className="flex min-h-dvh bg-canvas">
      <a
        href="#main-content"
        className="sr-only z-50 rounded-md bg-card px-3 py-2 text-body focus-ring focus:not-sr-only focus:absolute focus:top-2 focus:left-2"
      >
        {t("skipToContent")}
      </a>
      <aside className="sticky top-0 hidden h-dvh shrink-0 md:flex">
        <AppSidebar tenantName={tenantName} demo={demo} showOps={showOps} />
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <SellerHeader
          tenantName={tenantName}
          demo={demo}
          showOps={showOps}
          className="sticky top-0 z-30 md:hidden"
        />
        <main id="main-content" className="min-w-0 flex-1 bg-canvas">
          {children}
          {/* Clears the fixed bottom nav and its raised Create button on
              phones (2.5rem from md up and where the nav is hidden). Sticky
              bars use `bottom-above-nav`. */}
          <div aria-hidden className="bottom-nav-spacer" />
        </main>
      </div>
      <BottomNav />
    </div>
  );
}
