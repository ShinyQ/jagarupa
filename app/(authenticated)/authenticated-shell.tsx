"use client";

import { AppShell } from "@/components/layout/app-shell";
import { DashboardProvider } from "@/lib/dashboard-context";
import type { SessionUser } from "@/lib/types/session";

export function AuthenticatedShell({
  user,
  children,
}: {
  user: SessionUser;
  children: React.ReactNode;
}) {
  return (
    <DashboardProvider initialUser={user}>
      <AppShell>{children}</AppShell>
    </DashboardProvider>
  );
}
