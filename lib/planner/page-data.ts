import "server-only";

import { getCampaignOptions } from "@/lib/actions/campaign/options.actions";
import { getEngineCatalog } from "@/lib/actions/images/catalog.actions";
import { listSkuClusters } from "@/lib/actions/library/skus.actions";
import { getPlannerSettings } from "@/lib/actions/planner/get-settings";
import { listCustomMoments } from "@/lib/actions/planner/list-custom-moments";
import { OCCURRENCE_ID_PATTERN, type PlannerTimeZone, PLANNER_LIMITS } from "@/lib/types/planner";

import { todayInZone } from "./format";

/** Planner time zone and today from the saved settings (Asia/Jakarta when unavailable). */
export async function plannerToday(): Promise<{
  timeZone: PlannerTimeZone;
  today: string;
  provinceSet: boolean;
  settings: Awaited<ReturnType<typeof getPlannerSettings>>;
}> {
  const settings = await getPlannerSettings();
  const timeZone = settings.ok ? settings.data.timeZone : "Asia/Jakarta";
  return {
    timeZone,
    today: todayInZone(timeZone),
    provinceSet: settings.ok ? !!settings.data.province : true,
    settings,
  };
}

/** Occurrence ids from a `?occ=a,b` query value (bounded, validated). */
export function parseOccurrenceIds(raw: string | string[] | undefined): string[] {
  const value = Array.isArray(raw) ? raw.join(",") : (raw ?? "");
  return [
    ...new Set(
      value
        .split(",")
        .map((id) => id.trim())
        .filter((id) => OCCURRENCE_ID_PATTERN.test(id)),
    ),
  ].slice(0, PLANNER_LIMITS.maxItemsPerPlan);
}

/** Product names and thumbnails, channels and presets for the plan pages. */
export async function plannerCatalog() {
  const [options, skus, custom, engines] = await Promise.all([
    getCampaignOptions(),
    listSkuClusters(),
    listCustomMoments(),
    getEngineCatalog(),
  ]);
  const thumbs: Record<string, string | null> = {};
  if (skus.ok) for (const sku of skus.data) thumbs[sku.id] = sku.coverThumb ?? null;
  const products = options.ok ? options.data.products : [];
  const productNames = Object.fromEntries(products.map((p) => [p.skuClusterId, p.name]));
  const customNames: Record<string, string> = {};
  if (custom.ok) {
    for (const moment of custom.data) {
      if (moment.customMomentId) customNames[moment.customMomentId] = moment.name;
    }
  }
  return {
    options,
    products,
    productNames,
    thumbs,
    customNames,
    channels: options.ok ? options.data.channels : [],
    presets: options.ok ? options.data.presets : [],
    engineCatalog: engines.ok ? engines.data : null,
  };
}
