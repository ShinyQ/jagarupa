"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import { apiJson } from "@/lib/api-client";

import type { CreditSummary } from "./credits.types";

/** Credit balance and recent ledger entries of the active tenant. */
export async function getCredits(): Promise<ActionResult<CreditSummary>> {
  return withActionResult(() => apiJson<CreditSummary>("/api/v1/credits"));
}
