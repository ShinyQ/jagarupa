import { cache } from "react";

import "server-only";

import { ActionError } from "@/lib/actions/action-result";
import { readSession } from "@/lib/actions/auth/auth.repository";
import { apiJson } from "@/lib/api-client";

import type {
  IdentityResolveRequest,
  IdentityResolveResponse,
  MeResponse,
  TenantContext,
} from "./tenancy.types";

/**
 * Current person and tenant from `GET /api/v1/me`, cached for the request
 * (roles are never stored in the cookie, research R2).
 */
export const loadTenantContext = cache(async (): Promise<TenantContext> => {
  const session = await readSession();
  if (!session) throw new ActionError("UNAUTHENTICATED");
  if (!session.activeTenantId) throw new ActionError("NO_ACCESS");
  const me = await apiJson<MeResponse>("/api/v1/me");
  return {
    userId: me.userId,
    displayName: me.displayName,
    email: me.email ?? session.email ?? null,
    demo: me.demo,
    tenant: me.activeTenant,
    roles: me.roles,
    permissions: me.permissions ?? [],
  };
});

/** Upsert the signed-in person and resolve their one tenant (server-only sign-in step). */
export async function resolveIdentity(
  userId: string,
  body: IdentityResolveRequest,
): Promise<IdentityResolveResponse> {
  return apiJson<IdentityResolveResponse>("/api/v1/identity/resolve", {
    method: "POST",
    signIn: true,
    identity: { userId, tenantId: null, demo: body.provider === "demo" },
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}
