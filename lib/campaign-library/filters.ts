import { CAMPAIGNS_HREF } from "@/lib/nav/seller-menu";
import { CHANNEL_ID_PATTERN, SKU_ID_PATTERN } from "@/lib/types/campaign";
import type { CampaignListQuery } from "@/lib/types/campaign-library";

/** Campaign library screen state kept in the URL so views are shareable and server-rendered. */
export type CampaignFilters = {
  q: string;
  channel: string;
  occasion: string;
  sku: string;
  from: string;
  to: string;
};

type RawParams = Record<string, string | string[] | undefined>;

const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const OCCASION_PATTERN = /^[a-z0-9_]{1,40}$/;
const KEYS = ["q", "channel", "occasion", "sku", "from", "to"] as const;

function first(value: string | string[] | undefined): string {
  return (Array.isArray(value) ? value[0] : value) ?? "";
}

function matching(pattern: RegExp, value: string): string {
  return pattern.test(value) ? value : "";
}

export function parseCampaignFilters(params: RawParams): CampaignFilters {
  return {
    q: first(params.q).trim().slice(0, 100),
    channel: matching(CHANNEL_ID_PATTERN, first(params.channel)),
    occasion: matching(OCCASION_PATTERN, first(params.occasion)),
    sku: matching(SKU_ID_PATTERN, first(params.sku)),
    from: matching(DATE_PATTERN, first(params.from)),
    to: matching(DATE_PATTERN, first(params.to)),
  };
}

/** Number of active filters (search excluded). */
export function activeCampaignFilterCount(filters: CampaignFilters): number {
  return [filters.channel, filters.occasion, filters.sku, filters.from, filters.to].filter(
    Boolean,
  ).length;
}

export function toCampaignListQuery(filters: CampaignFilters): CampaignListQuery {
  return {
    channelId: filters.channel,
    occasion: filters.occasion,
    skuId: filters.sku,
    approvedFrom: filters.from,
    approvedTo: filters.to,
    search: filters.q,
  };
}

export function campaignsHref(filters: CampaignFilters): string {
  const params = new URLSearchParams();
  for (const key of KEYS) {
    if (filters[key]) params.set(key, filters[key]);
  }
  const query = params.toString();
  return query ? `${CAMPAIGNS_HREF}?${query}` : CAMPAIGNS_HREF;
}

/** Filter labels resolved on the server (channel, occasion and product names). */
export type CampaignFilterOptions = {
  channels: Array<{ id: string; label: string }>;
  occasions: Array<{ id: string; label: string }>;
  products: Array<{ id: string; label: string }>;
};

/** Localized channel and occasion names by id, resolved on the server. */
export type CampaignLabels = {
  channels: Record<string, string>;
  occasions: Record<string, string>;
};

export function labelsFromOptions(options: CampaignFilterOptions): CampaignLabels {
  return {
    channels: Object.fromEntries(options.channels.map((c) => [c.id, c.label])),
    occasions: Object.fromEntries(options.occasions.map((o) => [o.id, o.label])),
  };
}
