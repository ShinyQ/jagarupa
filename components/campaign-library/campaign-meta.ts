import type { CampaignLabels } from "@/lib/campaign-library/filters";
import type { AppLocale } from "@/lib/i18n/locale";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import type { CampaignCard } from "@/lib/types/campaign-library";

export function appLocale(raw: string): AppLocale {
  return isLocale(raw) ? raw : DEFAULT_LOCALE;
}

export function channelName(labels: CampaignLabels, id: string): string {
  return labels.channels[id] ?? id.replace(/_/g, " ");
}

export function occasionName(
  labels: CampaignLabels,
  id: string,
): string | null {
  if (!id || id === "none") return null;
  return labels.occasions[id] ?? id.replace(/_/g, " ");
}

/** Visible name of a campaign: product name first, then the sanitized label. */
export function campaignName(campaign: CampaignCard): string {
  return (
    campaign.productName.trim() || campaign.label.trim() || campaign.campaignId
  );
}

/** Final scores are 0..1 or 0..100 depending on the rubric; shown as a whole number. */
export function scoreText(score: number): string {
  if (!Number.isFinite(score)) return "-";
  return String(Math.round(score <= 1 ? score * 100 : score));
}
