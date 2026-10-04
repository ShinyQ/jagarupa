import Link from "next/link";

import { useLocale, useTranslations } from "next-intl";

import { AssetThumb } from "@/components/library/asset-thumb";
import { PhotoPill, PhotoPills } from "@/components/library/photo-pill";
import { Tag } from "@/components/ui/tag";
import type { CampaignLabels } from "@/lib/campaign-library/filters";
import { formatDate } from "@/lib/i18n/format";
import { campaignHref } from "@/lib/nav/seller-menu";
import type { CampaignCard as CampaignCardData } from "@/lib/types/campaign-library";

import {
  appLocale,
  campaignName,
  channelName,
  occasionName,
  scoreText,
} from "./campaign-meta";

/** Channel badges with their names as text (state is never shown by color alone). */
export function ChannelTags({
  channelIds,
  labels,
  max = 3,
}: {
  channelIds: string[];
  labels: CampaignLabels;
  max?: number;
}) {
  const shown = channelIds.slice(0, max);
  const rest = channelIds.length - shown.length;
  return (
    <ul className="flex min-w-0 flex-wrap gap-1">
      {shown.map((id) => (
        <li key={id} className="min-w-0">
          <Tag variant="neutral" className="max-w-full truncate">
            {channelName(labels, id)}
          </Tag>
        </li>
      ))}
      {rest > 0 ? (
        <li>
          <Tag variant="outline" className="tabular-nums">
            +{rest}
          </Tag>
        </li>
      ) : null}
    </ul>
  );
}

/**
 * Approved campaign card (FR-035): the cover photo leads with an "approved"
 * pill on it, then product name, occasion, channel badges, approved image
 * count and best score.
 */
export function CampaignCard({
  campaign,
  labels,
}: {
  campaign: CampaignCardData;
  labels: CampaignLabels;
}) {
  const t = useTranslations("campaignLibrary.card");
  const locale = appLocale(useLocale());
  const name = campaignName(campaign);
  const occasion = occasionName(labels, campaign.occasion);
  return (
    <Link
      href={campaignHref(campaign.campaignId)}
      aria-label={t("open", { name })}
      className="group flex h-full w-full flex-col gap-2 rounded-lg outline-hidden focus-ring"
    >
      <div className="relative overflow-hidden rounded-lg bg-neutral-bg3 transition-opacity duration-150 ease-jr group-hover:opacity-90 group-active:opacity-80 motion-reduce:transition-none">
        <AssetThumb
          src={campaign.coverUrl}
          alt={t("coverAlt", { name })}
          hiddenLabel={t("noCover")}
        />
        <PhotoPills>
          <PhotoPill tone="ok">
            {t("approvedOn", { date: formatDate(campaign.approvedAt, locale) })}
          </PhotoPill>
        </PhotoPills>
      </div>
      <div className="flex min-w-0 flex-1 flex-col gap-1 px-0.5">
        <p className="truncate text-body font-semibold text-neutral-fg1 group-hover:underline">
          {name}
        </p>
        <p className="truncate text-caption text-neutral-fg2">
          {occasion ?? t("noOccasion")}
        </p>
        <ChannelTags channelIds={campaign.channelIds} labels={labels} max={2} />
        <p className="mt-auto flex flex-wrap gap-x-3 text-caption text-neutral-fg3 tabular-nums">
          <span>{t("assets", { count: campaign.approvedAssetCount })}</span>
          <span>
            {t("score", { score: scoreText(campaign.bestFinalScore) })}
          </span>
        </p>
      </div>
    </Link>
  );
}
