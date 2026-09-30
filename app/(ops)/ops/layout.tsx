import type { ReactNode } from "react";

import { getTranslations } from "next-intl/server";
import { redirect } from "next/navigation";
import { after } from "next/server";

import { ShieldX } from "lucide-react";

import { OpsShell } from "@/components/ops/ops-shell";
import { EmptyState } from "@/components/ui/empty-state";
import { readSession } from "@/lib/actions/auth/auth.repository";
import { internalFetch } from "@/lib/api-client";

/**
 * Operator area guard (013 FR-005, US9 scenario 4): only sessions flagged
 * `platformOps` at Entra ID sign-in get the operator view. Everyone else
 * (demo, tenant owners, non-allowlisted staff) sees "tidak punya akses"; the
 * refused attempt is sent to the api, which audits it as `health.ops_refused`.
 */
export default async function OpsLayout({ children }: { children: ReactNode }) {
  const session = await readSession();
  if (!session) redirect("/login");

  if (!session.platformOps || session.demo) {
    const identity = {
      userId: session.userId,
      tenantId: session.activeTenantId,
      demo: session.demo,
      platformOps: false,
    };
    after(() =>
      internalFetch("/api/v1/ops/brand-health", {
        identity,
        signal: AbortSignal.timeout(5_000),
      }).catch(() => undefined),
    );
    const t = await getTranslations("ops.forbidden");
    return (
      <OpsShell email={session.email}>
        <div className="mx-auto w-full max-w-xl px-4 pt-10">
          <EmptyState
            icon={ShieldX}
            tone="destructive"
            title={t("title")}
            description={t("body")}
            className="rounded-lg border border-neutral-stroke2 bg-card"
          />
        </div>
      </OpsShell>
    );
  }

  return <OpsShell email={session.email}>{children}</OpsShell>;
}
