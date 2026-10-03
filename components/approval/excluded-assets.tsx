"use client";

import { useTranslations } from "next-intl";

import { Ban } from "lucide-react";

import { useCampaignText } from "@/components/campaign/use-campaign-text";
import { usePackText } from "@/components/listing-pack/use-pack-text";
import type { ExcludedAsset } from "@/lib/types/approval";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/**
 * Assets that cannot be approved (FR-012, US1 scenario 3): the channel, the
 * reason, and for BLOCKER findings the rule with its plain-language fix.
 */
export function ExcludedAssets({ assets }: { assets: ExcludedAsset[] }) {
  const t = useTranslations("approval");
  const { findingNote } = useCampaignText();
  const { channelLabel } = usePackText();
  if (assets.length === 0) return null;

  return (
    <section aria-labelledby="approval-excluded" className="flex flex-col gap-2">
      <h3 id="approval-excluded" className="text-body font-semibold text-neutral-fg1">
        {t("excluded.heading")}
      </h3>
      <ul className="flex flex-col gap-2">
        {assets.map((asset) => (
          <li
            key={asset.composedAssetId}
            className="flex flex-col gap-1 rounded-md bg-status-danger-bg p-3"
          >
            <p className="flex items-center gap-2 text-body font-semibold text-neutral-fg1">
              <Ban aria-hidden strokeWidth={ICON_STROKE} className="size-4 shrink-0 text-status-danger-fg" />
              <span className="min-w-0 flex-1">{channelLabel({ channelId: asset.channelId, labelKey: `channels.label.${asset.channelId}` })}</span>
              <span className="shrink-0 text-caption font-normal text-status-danger-fg">
                {t("excluded.cannotApprove")}
              </span>
            </p>
            <p className="text-caption text-neutral-fg2">{t(`excluded.${asset.reason}`)}</p>
            {(asset.ruleIds ?? []).map((ruleId) => (
              <p key={ruleId} className="text-caption text-neutral-fg1">
                <span className="font-mono text-neutral-fg3">{t("openItems.rule", { ruleId })}</span>
                {". "}
                {findingNote(ruleId)}
              </p>
            ))}
          </li>
        ))}
      </ul>
    </section>
  );
}
