import { useLocale, useTranslations } from "next-intl";
import Link from "next/link";

import { CheckCircle2 } from "lucide-react";

import { AssetThumb } from "@/components/library/asset-thumb";
import { Tag } from "@/components/ui/tag";
import type { CampaignLabels } from "@/lib/campaign-library/filters";
import { formatDate } from "@/lib/i18n/format";
import { campaignHref } from "@/lib/nav/seller-menu";
import type { CampaignCard as CampaignCardData } from "@/lib/types/campaign-library";

import { appLocale, campaignName, channelName, occasionName } from "./campaign-meta";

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
 * Approved campaign card (FR-035): cover image, product name, occasion,
 * channel badges, approved asset count and approval date.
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
      className="flex h-full w-full flex-col overflow-hidden rounded-lg border border-neutral-stroke2 bg-card outline-hidden focus-ring transition-colors duration-100 hover:border-border-strong active:bg-neutral-bg2"
    >
      <AssetThumb
        src={campaign.coverUrl}
        alt={t("coverAlt", { name })}
        hiddenLabel={t("noCover")}
      />
      <div className="flex min-w-0 flex-1 flex-col gap-1.5 p-2.5">
        <p className="truncate text-body font-semibold text-neutral-fg1">{name}</p>
        <p className="truncate text-caption text-neutral-fg2">
          {occasion ?? t("noOccasion")}
        </p>
        <ChannelTags channelIds={campaign.channelIds} labels={labels} max={2} />
        <p className="mt-auto flex items-center gap-1 text-caption text-status-success-fg">
          <CheckCircle2 aria-hidden strokeWidth={1.5} className="size-3.5 shrink-0" />
          <span className="truncate">
            {t("approvedOn", { date: formatDate(campaign.approvedAt, locale) })}
          </span>
        </p>
        <p className="text-caption text-neutral-fg3 tabular-nums">
          {t("assets", { count: campaign.approvedAssetCount })}
        </p>
      </div>
    </Link>
  );
}
