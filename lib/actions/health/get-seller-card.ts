"use server";

import type { ActionResult } from "@/lib/actions/action-result";
import { withActionResult } from "@/lib/actions/middleware.actions";
import type { SellerCardPeriod, SellerHealthCard } from "@/lib/types/health";

import { healthGet } from "./health.service";

/** Seller home health card for this month (default) or the last 30 days (FR-036). */
export async function getSellerHealthCard(
  period: SellerCardPeriod = "month",
): Promise<ActionResult<SellerHealthCard>> {
  return withActionResult(() =>
    healthGet<SellerHealthCard>(
      "/api/v1/brand-health/card",
      `period=${period === "30d" ? "30d" : "month"}`,
      "card",
    ),
  );
}
