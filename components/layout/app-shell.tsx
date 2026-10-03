import type { ReactNode } from "react";

import { getTranslations } from "next-intl/server";

import { AppSidebar } from "@/components/layout/sidebar";
import { BottomNav } from "@/components/seller/bottom-nav";
import { SellerHeader } from "@/components/seller/seller-header";

/**
 * Seller surface frame (spec 017): slim white header and bottom navigation
 * below md, espresso rail from md up. The content canvas scrolls on its own.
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
    <div className="flex h-dvh overflow-hidden bg-canvas">
      <a
        href="#main-content"
        className="sr-only z-50 rounded-md bg-card px-3 py-2 text-body focus-ring focus:not-sr-only focus:absolute focus:top-2 focus:left-2"
      >
        {t("skipToContent")}
      </a>
      <aside className="hidden h-full shrink-0 md:flex">
        <AppSidebar tenantName={tenantName} demo={demo} showOps={showOps} />
      </aside>
      <div className="flex min-w-0 flex-1 flex-col">
        <SellerHeader
          tenantName={tenantName}
          demo={demo}
          showOps={showOps}
          className="md:hidden"
        />
        <main
          id="main-content"
          className="min-h-0 min-w-0 flex-1 scrollbar-thin overflow-y-auto overscroll-none bg-canvas"
        >
          {children}
          {/* Spacer instead of padding: scroll-container padding shrinks the
              sticky area, which would lift sticky action bars off the bottom
              nav. Clears the nav and its raised Create button on phones. */}
          <div
            aria-hidden
            className="h-[calc(7rem+env(safe-area-inset-bottom))] md:h-10"
          />
        </main>
      </div>
      <BottomNav />
    </div>
  );
}
