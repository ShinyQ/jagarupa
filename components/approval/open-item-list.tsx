"use client";

import { useTranslations } from "next-intl";

import { Info, ShieldAlert, TriangleAlert } from "lucide-react";

import { useCampaignText } from "@/components/campaign/use-campaign-text";
import { usePackText } from "@/components/listing-pack/use-pack-text";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import type { EligibleAsset, OpenItem } from "@/lib/types/approval";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export function openItemKey(item: OpenItem): string {
  return `${item.kind}:${item.composedAssetId ?? "run"}:${item.findingFingerprint ?? item.ruleId ?? ""}`;
}

/** Advice label: 010 rules packs are unverified in v1, so findings are advice (FR-012). */
function AdviceNote() {
  const t = useTranslations("approval.panel");
  return (
    <p className="flex items-start gap-1.5 text-caption text-neutral-fg2">
      <Info aria-hidden strokeWidth={ICON_STROKE} className="mt-0.5 size-3.5 shrink-0 text-status-warning-fg" />
      {t("advice")}
    </p>
  );
}

/**
 * Open items that block approval: unconfirmed MAJOR findings (confirm with a
 * reason) and safety reviews (tick the acknowledgement), FR-012, FR-013.
 */
export function OpenItemList({
  items,
  assets,
  canConfirm,
  acknowledged,
  onToggleAck,
  onConfirm,
  disabled,
  showAck = true,
}: {
  items: OpenItem[];
  assets: EligibleAsset[];
  canConfirm: boolean;
  acknowledged: ReadonlySet<string>;
  onToggleAck: (composedAssetId: string, checked: boolean) => void;
  onConfirm: (item: OpenItem) => void;
  disabled: boolean;
  /** The acknowledgement is given in the export action sheet (009), not on the result screen. */
  showAck?: boolean;
}) {
  const t = useTranslations("approval");
  const { findingNote } = useCampaignText();
  const { channelLabel } = usePackText();
  if (items.length === 0) return null;

  const assetLabel = (id: string | null) => {
    const asset = id ? assets.find((a) => a.composedAssetId === id) : null;
    return asset ? channelLabel({ channelId: asset.channelId, labelKey: `channels.label.${asset.channelId}` }) : null;
  };

  return (
    <section aria-labelledby="approval-open-items" className="flex flex-col gap-2">
      <h3 id="approval-open-items" className="text-body font-semibold text-neutral-fg1">
        {t("openItems.heading")}
      </h3>
      <ul className="flex flex-col gap-2">
        {items.map((item) => {
          const channel = assetLabel(item.composedAssetId);
          const safety = item.kind === "safety_review";
          const Icon = safety ? ShieldAlert : TriangleAlert;
          return (
            <li
              key={openItemKey(item)}
              data-testid={`open-item-${item.kind}`}
              className="flex flex-col gap-2 rounded-md bg-status-warning-bg p-3"
            >
              <p className="flex items-start gap-2 text-body font-semibold text-neutral-fg1">
                <Icon aria-hidden strokeWidth={ICON_STROKE} className="mt-0.5 size-4 shrink-0 text-status-warning-fg" />
                <span className="min-w-0 flex-1">
                  {t(`openItems.${item.kind}`)}
                  {channel ? <span className="block text-caption font-normal text-neutral-fg2">{channel}</span> : null}
                </span>
              </p>
              {item.ruleId ? (
                <p className="text-body text-neutral-fg1">
                  {findingNote(item.ruleId, item.messageKey)}
                  <span className="block font-mono text-caption text-neutral-fg3">
                    {t("openItems.rule", { ruleId: item.ruleId })}
                  </span>
                </p>
              ) : null}
              {item.kind === "major_unconfirmed" ? (
                <>
                  <AdviceNote />
                  {canConfirm && item.findingFingerprint && item.ruleId ? (
                    <Button
                      type="button"
                      variant="outline"
                      className="min-h-11 self-start"
                      disabled={disabled}
                      onClick={() => onConfirm(item)}
                    >
                      {t("actions.confirm")}
                    </Button>
                  ) : null}
                </>
              ) : null}
              {safety && showAck && item.composedAssetId ? (
                <Checkbox
                  className="min-h-11"
                  label={t("panel.safetyAck")}
                  checked={acknowledged.has(item.composedAssetId)}
                  disabled={disabled}
                  onChange={(e) => onToggleAck(item.composedAssetId as string, e.target.checked)}
                />
              ) : null}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
