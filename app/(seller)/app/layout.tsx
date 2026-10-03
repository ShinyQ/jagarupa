import type { ReactNode } from "react";

import { redirect } from "next/navigation";

import { getTranslations } from "next-intl/server";

import { AppShell } from "@/components/layout/app-shell";
import { ServiceWorkerRegister } from "@/components/seller/sw-register";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { readSession } from "@/lib/actions/auth/auth.repository";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { hasPlatformOps, OPS_HOME_HREF } from "@/lib/auth/ops";

/**
 * Seller surface guard (FR-027): no or invalid session goes to sign-in; no
 * tenant goes to the no-access page. Tenant data comes from the api only.
 */
export default async function SellerLayout({
  children,
}: {
  children: ReactNode;
}) {
  const session = await readSession();
  if (!session) redirect("/login");
  // A platform operator without a seller tenant works in the operator area (013).
  if (!session.activeTenantId) {
    redirect(hasPlatformOps(session) ? OPS_HOME_HREF : "/no-access");
  }

  const ctx = await getTenantContext();
  if (!ctx.ok) {
    const { code } = ctx.error;
    if (code === "UNAUTHENTICATED") redirect("/login");
    if (
      code === "TENANT_FORBIDDEN" &&
      ctx.error.details?.reason === "suspended"
    ) {
      redirect("/no-access?reason=suspended");
    }
    if (code === "NO_ACCESS" || code === "TENANT_FORBIDDEN") {
      redirect("/no-access");
    }
    const t = await getTranslations("seller.shell");
    const tc = await getTranslations("common");
    return (
      <main className="flex min-h-dvh items-center justify-center bg-canvas px-4">
        <ErrorState
          title={t("loadErrorTitle")}
          description={t("loadErrorBody")}
          retry={
            <Button asChild variant="primary" size="lg">
              <a href="/app">{tc("retry")}</a>
            </Button>
          }
        />
      </main>
    );
  }

  return (
    <AppShell
      tenantName={ctx.data.tenant.displayName}
      demo={ctx.data.demo}
      showOps={hasPlatformOps(session)}
    >
      <ServiceWorkerRegister />
      {children}
    </AppShell>
  );
}
