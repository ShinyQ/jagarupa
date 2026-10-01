import type { ReactNode } from "react";

import { getTranslations } from "next-intl/server";
import { redirect } from "next/navigation";
import { after } from "next/server";

import { ShieldX } from "lucide-react";

import { OpsShell } from "@/components/ops/ops-shell";
import { EmptyState } from "@/components/ui/empty-state";
import { readSession } from "@/lib/actions/auth/auth.repository";
import { internalFetch } from "@/lib/api-client";
import { hasPlatformOps } from "@/lib/auth/ops";

/**
 * The single operator area guard and shell (013 FR-005, US9 scenario 4; 016
 * eval, traces and audit). No session goes to sign-in. Only sessions flagged
 * `platformOps` at Entra ID sign-in and still on `PLATFORM_OPS_ALLOWLIST` get
 * the operator view; everyone else (demo, tenant owners, non-allowlisted
 * staff) sees "tidak punya akses" and the refused attempt is sent to the api,
 * which audits it as `health.ops_refused`. The api re-checks every
 * `/api/v1/ops/*` call.
 */
export default async function OpsLayout({ children }: { children: ReactNode }) {
  const session = await readSession();
  if (!session) redirect("/login");
  const hasTenant = !!session.activeTenantId;

  if (!hasPlatformOps(session)) {
    const identity = {
      userId: session.userId,
      tenantId: session.activeTenantId,
      demo: session.demo,
    };
    after(() =>
      internalFetch("/api/v1/ops/brand-health", {
        identity,
        signal: AbortSignal.timeout(5_000),
      }).catch(() => undefined),
    );
    const t = await getTranslations("ops.forbidden");
    return (
      <OpsShell hasTenant={hasTenant}>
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

  return <OpsShell hasTenant={hasTenant}>{children}</OpsShell>;
}
