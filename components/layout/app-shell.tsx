import type { ReactNode } from "react";

import { getTranslations } from "next-intl/server";

import { AppSidebar } from "@/components/layout/sidebar";
import { BottomNav } from "@/components/seller/bottom-nav";
import { SellerHeader } from "@/components/seller/seller-header";

/**
 * Seller surface frame: top header, side navigation from md up, bottom
 * navigation below md. The content canvas scrolls on its own.
 */
export async function AppShell({
  tenantName,
  demo,
  children,
}: {
  tenantName: string;
  demo: boolean;
  children: ReactNode;
}) {
  const t = await getTranslations("common");
  return (
    <div className="flex h-dvh flex-col overflow-hidden bg-canvas">
      <a
        href="#main-content"
        className="sr-only z-50 rounded-md bg-card px-3 py-2 text-body focus:not-sr-only focus:absolute focus:top-2 focus:left-2 focus-ring"
      >
        {t("skipToContent")}
      </a>
      <SellerHeader tenantName={tenantName} demo={demo} />
      <div className="flex min-h-0 flex-1">
        <aside className="hidden h-full shrink-0 md:flex">
          <AppSidebar />
        </aside>
        <main
          id="main-content"
          className="min-h-0 min-w-0 flex-1 scrollbar-thin overflow-y-auto overscroll-none bg-canvas pb-24 md:pb-8"
        >
          {children}
        </main>
      </div>
      <BottomNav />
    </div>
  );
}
