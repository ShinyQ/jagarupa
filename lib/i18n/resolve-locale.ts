import { cookies } from "next/headers";

import "server-only";

import { readSession } from "@/lib/actions/auth/auth.repository";
import { loadTenantContext } from "@/lib/actions/tenancy/tenancy.service";

import { type AppLocale, DEFAULT_LOCALE, isLocale, LOCALE_COOKIE } from "./locale";

/**
 * Active locale (FR-036): the device cookie `jr_locale`, else the tenant
 * default when a tenant session exists, else English (constitution XII).
 */
export async function resolveLocale(): Promise<AppLocale> {
  const store = await cookies();
  const fromCookie = store.get(LOCALE_COOKIE)?.value;
  if (isLocale(fromCookie)) return fromCookie;

  try {
    const session = await readSession();
    if (session?.activeTenantId) {
      const ctx = await loadTenantContext();
      if (isLocale(ctx.tenant.settings.locale)) return ctx.tenant.settings.locale;
    }
  } catch {
    // No tenant context (signed out, api down): fall back to the default.
  }
  return DEFAULT_LOCALE;
}
