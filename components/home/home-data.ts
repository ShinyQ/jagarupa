import "server-only";

import { cache } from "react";

import { getSellerHealthCard } from "@/lib/actions/health/get-seller-card";
import { listSkuClusters } from "@/lib/actions/library/skus.actions";
import type { Run } from "@/lib/actions/runs/runs.types";
import type { SellerHealthCard } from "@/lib/types/health";

/** Request-scoped loaders shared by the Home sections (one api call per request). */
export const loadHomeHealthCard = cache(() => getSellerHealthCard("month"));
export const loadHomeSkus = cache(() => listSkuClusters());

/** Run kinds a seller thinks of as "my promos" (system and setup runs stay out). */
const PROMO_KINDS: ReadonlySet<string> = new Set(["campaign", "campaign_replay"]);

export function isPromoRun(run: Run): boolean {
  return PROMO_KINDS.has(run.kind);
}

const MONTH_FORMAT = new Intl.DateTimeFormat("en-CA", {
  year: "numeric",
  month: "2-digit",
  timeZone: "Asia/Jakarta",
});

/** `YYYY-MM` of a date in Jakarta time, the zone of the health card month. */
export function jakartaMonth(value: string | Date): string {
  const date = typeof value === "string" ? new Date(value) : value;
  return Number.isNaN(date.getTime()) ? "" : MONTH_FORMAT.format(date);
}

/** Brand score 0..100 from the final brand check pass rate; null with nothing checked. */
export function brandScoreOf(card: SellerHealthCard): number | null {
  const { passed, total } = card.finalCompliance;
  if (total <= 0) return null;
  return Math.round((passed / total) * 100);
}

/** Product cover links by display name, to stand in for promos without a hero image. */
export function coverByName(
  skus: Awaited<ReturnType<typeof listSkuClusters>>,
): Map<string, string> {
  const map = new Map<string, string>();
  if (!skus.ok) return map;
  for (const sku of skus.data) {
    if (sku.coverThumb && !map.has(sku.name)) map.set(sku.name, sku.coverThumb);
  }
  return map;
}
