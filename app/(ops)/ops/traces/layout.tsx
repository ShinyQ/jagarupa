import type { ReactNode } from "react";

import { OpsShell } from "@/components/eval/ops-shell";
import { requirePlatformOps } from "@/lib/auth/ops";

/**
 * Operator guard (016, 013 allowlist): no session goes to sign-in; a session
 * without the platform operations flag (tenant owners, demo) goes to the
 * no-access page. The api re-checks every `/api/v1/ops/*` call.
 */
export default async function OpsTracesLayout({
  children,
}: {
  children: ReactNode;
}) {
  const session = await requirePlatformOps();
  return <OpsShell hasTenant={!!session.activeTenantId}>{children}</OpsShell>;
}
