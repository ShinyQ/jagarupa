"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";

import { loadTenantContext } from "./tenancy.service";
import type { TenantContext } from "./tenancy.types";

/** Active tenant, roles and permissions of the signed-in person. */
export async function getTenantContext(): Promise<ActionResult<TenantContext>> {
  return withActionResult(() => loadTenantContext());
}
