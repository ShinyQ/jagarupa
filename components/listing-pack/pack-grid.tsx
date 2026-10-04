"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";

import { PageGrid, PageGridAside, PageGridMain } from "@/components/layout/page-grid";
import { MessageBar } from "@/components/ui/message-bar";
import { Switch } from "@/components/ui/switch";
import type { ListingPack } from "@/lib/types/listing-pack";
import { cn } from "@/lib/utils";

import { CaptionPanel } from "./caption-panel";
import { ChannelCard } from "./channel-card";
import { ExportApprovalProvider } from "./export-approval";
import { ExportBar, LockBar, packLockReason } from "./export-bar";
import { NotMadeCard } from "./missing-card";

/** Display-only extras read by the page: brief channels, channel ratios and the fix target. */
export type PackExtras = {
  /** Channels chosen in the brief, in brief order. */
  briefChannels: string[];
  /** CSS aspect ratio per channel id ("9 / 16"). */
  ratios: Record<string, string>;
  /** "Fix N things" target while open findings lock the files. */
  fix: { count: number; href: string } | null;
};

/**
 * Listing pack (US3; 017 B5): a slim amber bar with "Fix N things" while
 * the files are locked, then every channel chosen in the brief at its real
 * aspect ratio (3 columns at desktop width; a "not made in this run" card
 * when the pack carries no card for a chosen channel), and a sticky rail
 * with the share and ZIP actions (once unlocked; above the cards on phones)
 * and the captions.
 */
export function PackGrid({ pack, extras }: { pack: ListingPack; extras: PackExtras }) {
  const t = useTranslations("listingPack");
  const [showSafeZone, setShowSafeZone] = useState(false);
  const withFiles = pack.cards.some((card) => card.composedAssetId);
  const lock = packLockReason(pack);
  const present = new Set(pack.cards.map((card) => card.channelId));
  const notMade = extras.briefChannels.filter((id) => !present.has(id));
  const count = pack.cards.length + notMade.length;

  return (
    <ExportApprovalProvider runId={pack.runId} approval={pack.approval}>
      <div className="flex flex-col gap-4">
        {lock ? <LockBar reason={lock} fix={extras.fix} /> : <ExportBar pack={pack} className="lg:hidden" />}

        {pack.composition !== "done" ? (
          <MessageBar intent={pack.composition === "failed" ? "warning" : "info"}>
            {t(`composition.${pack.composition}`)}
          </MessageBar>
        ) : null}

        <PageGrid variant="8-4">
          <PageGridMain className="gap-3">
            <section aria-labelledby="pack-channels" className="flex flex-col gap-3">
              <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
                <h2 id="pack-channels" className="text-title3 text-neutral-fg1">
                  {t("channelsTitle", { count })}
                </h2>
                {withFiles ? (
                  <Switch
                    label={t("safeZone.toggle")}
                    checked={showSafeZone}
                    onChange={(event) => setShowSafeZone(event.target.checked)}
                    className="min-h-11 sm:ml-auto"
                  />
                ) : null}
              </div>
              {showSafeZone ? <p className="text-caption text-neutral-fg3">{t("safeZone.hint")}</p> : null}
              {count === 0 ? (
                <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2">
                  {t("empty")}
                </p>
              ) : (
                <div
                  className={cn(
                    "stagger-in grid grid-cols-1 items-start gap-3",
                    count === 1 ? "sm:max-w-md" : count === 2 ? "sm:grid-cols-2" : "sm:grid-cols-2 xl:grid-cols-3",
                  )}
                >
                  {pack.cards.map((card) => (
                    <ChannelCard
                      key={card.channelId}
                      runId={pack.runId}
                      card={card}
                      showSafeZone={showSafeZone}
                      ratio={extras.ratios[card.channelId]}
                    />
                  ))}
                  {notMade.map((channelId) => (
                    <NotMadeCard
                      key={channelId}
                      runId={pack.runId}
                      channelId={channelId}
                      ratio={extras.ratios[channelId] ?? "1 / 1"}
                    />
                  ))}
                </div>
              )}
            </section>
            <p className="text-caption text-neutral-fg3">{t("catalogVersion", { version: pack.catalogVersion })}</p>
          </PageGridMain>
          <PageGridAside sticky>
            {lock ? null : <ExportBar pack={pack} className="hidden lg:flex" />}
            <CaptionPanel captions={pack.captions} />
          </PageGridAside>
        </PageGrid>
      </div>
    </ExportApprovalProvider>
  );
}
