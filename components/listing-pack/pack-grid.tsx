"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";

import { MessageBar } from "@/components/ui/message-bar";
import { Switch } from "@/components/ui/switch";
import type { ListingPack } from "@/lib/types/listing-pack";

import { CaptionPanel } from "./caption-panel";
import { ChannelCard } from "./channel-card";
import { ExportApprovalProvider } from "./export-approval";
import { ExportBar } from "./export-bar";

/**
 * Listing pack (US3): export actions first so share or ZIP is one tap from
 * the page, one card per channel (single column on phones, a grid from `sm`
 * up) and the captions (a side column on desktop).
 */
export function PackGrid({ pack }: { pack: ListingPack }) {
  const t = useTranslations("listingPack");
  const [showSafeZone, setShowSafeZone] = useState(false);
  const withFiles = pack.cards.some((card) => card.composedAssetId);

  return (
    <ExportApprovalProvider runId={pack.runId} approval={pack.approval}>
      <div className="flex flex-col gap-4">
        <ExportBar pack={pack} />

        {pack.composition !== "done" ? (
          <MessageBar intent={pack.composition === "failed" ? "warning" : "info"}>
            {t(`composition.${pack.composition}`)}
          </MessageBar>
        ) : null}

        <div className="flex flex-col gap-4 lg:grid lg:grid-cols-[minmax(0,1fr)_20rem] lg:items-start">
          <section aria-labelledby="pack-channels" className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
              <h2 id="pack-channels" className="sr-only">
                {t("title")}
              </h2>
              {withFiles ? (
                <Switch
                  label={t("safeZone.toggle")}
                  checked={showSafeZone}
                  onChange={(event) => setShowSafeZone(event.target.checked)}
                  className="min-h-11"
                />
              ) : null}
            </div>
            {showSafeZone ? <p className="text-caption text-neutral-fg3">{t("safeZone.hint")}</p> : null}
            {pack.cards.length === 0 ? (
              <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2">
                {t("empty")}
              </p>
            ) : (
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
                {pack.cards.map((card) => (
                  <ChannelCard key={card.channelId} runId={pack.runId} card={card} showSafeZone={showSafeZone} />
                ))}
              </div>
            )}
          </section>
          <CaptionPanel captions={pack.captions} />
        </div>
        <p className="text-caption text-neutral-fg3">{t("catalogVersion", { version: pack.catalogVersion })}</p>
      </div>
    </ExportApprovalProvider>
  );
}
