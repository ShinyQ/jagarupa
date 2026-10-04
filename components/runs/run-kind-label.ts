import { studioRunHref } from "@/lib/nav/seller-menu";
import { CAMPAIGN_RUN_KINDS } from "@/lib/types/campaign";

const KNOWN_KINDS = [
  "self_test",
  "library_ingest",
  "brand_kit",
  "image_probe",
  "campaign",
  "campaign_replay",
] as const;

export type RunKindKey = (typeof KNOWN_KINDS)[number] | "unknown";

/** Key under `runs.kind` for a run kind; unknown kinds fall back to a generic label. */
export function runKindKey(kind: string): RunKindKey {
  return (KNOWN_KINDS as readonly string[]).includes(kind)
    ? (kind as RunKindKey)
    : "unknown";
}

/** Promo runs (new promos and replays); everything else is system activity. */
export function isCampaignKind(kind: string): boolean {
  return (CAMPAIGN_RUN_KINDS as readonly string[]).includes(kind);
}

/** Promos open their Studio result; every other run opens its run details. */
export function runHref(run: { runId: string; kind: string }): string {
  return isCampaignKind(run.kind) ? studioRunHref(run.runId) : `/app/runs/${run.runId}`;
}

/** Plain past-tense label (`runs.done.<key>`) of a finished system run, or null. */
export function systemDoneKey(kind: string): "self_test" | "library_ingest" | "brand_kit" | "image_probe" | null {
  const key = runKindKey(kind);
  return key === "self_test" || key === "library_ingest" || key === "brand_kit" || key === "image_probe"
    ? key
    : null;
}

// Longest prefix first so `shopeefood_` wins over `shopee_`.
const CHANNEL_PLATFORMS: ReadonlyArray<readonly [string, string]> = [
  ["shopeefood_", "ShopeeFood"],
  ["shopee_", "Shopee"],
  ["tokopedia_", "Tokopedia"],
  ["tiktokshop_", "TikTok Shop"],
  ["tts_", "TikTok Shop"],
  ["tiktok_", "TikTok"],
  ["ig_", "Instagram"],
  ["wa_", "WhatsApp"],
  ["fb_", "Facebook"],
  ["meta_", "Meta"],
  ["lazada_", "Lazada"],
  ["blibli_", "Blibli"],
  ["google_", "Google"],
  ["gofood_", "GoFood"],
  ["grabfood_", "GrabFood"],
];

/** Short platform names (brand names, not translated) of channel ids, without repeats. */
export function channelPlatforms(channels: readonly string[] | null | undefined): string[] {
  const out: string[] = [];
  for (const id of channels ?? []) {
    const name = CHANNEL_PLATFORMS.find(([prefix]) => id.startsWith(prefix))?.[1] ?? id;
    if (!out.includes(name)) out.push(name);
  }
  return out;
}
