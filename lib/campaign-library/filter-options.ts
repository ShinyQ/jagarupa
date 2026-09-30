import "server-only";

import { getTranslations } from "next-intl/server";

import { getCampaignOptions } from "@/lib/actions/campaign/options.actions";

import type { CampaignFilterOptions } from "./filters";

/**
 * Channel, occasion and product names for filters and badges, resolved from
 * the 006 brief options with the message keys the Studio uses.
 */
export async function loadCampaignFilterOptions(): Promise<CampaignFilterOptions> {
  const [options, t] = await Promise.all([getCampaignOptions(), getTranslations()]);
  if (!options.ok) return { channels: [], occasions: [], products: [] };
  const label = (key: string, fallback: string) => (t.has(key) ? t(key) : fallback);
  return {
    channels: options.data.channels.map((c) => ({ id: c.id, label: label(c.labelKey, c.id) })),
    occasions: options.data.occasions.map((o) => ({ id: o.id, label: label(o.labelKey, o.id) })),
    products: options.data.products.map((p) => ({ id: p.skuClusterId, label: p.name })),
  };
}
