"use client";

import { Camera } from "lucide-react";

import type { PackCard } from "@/lib/types/listing-pack";

import { usePackText } from "./use-pack-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** Channel without a file: the reason and a retake tip (FR-047). */
export function MissingCard({ card }: { card: PackCard }) {
  const { t, channelLabel, missingReason, retakeTip } = usePackText();
  return (
    <article
      aria-label={channelLabel(card)}
      className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4"
    >
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="min-w-0 flex-1 text-subtitle font-semibold text-neutral-fg1">{channelLabel(card)}</h3>
        <span className="rounded-full bg-status-warning-bg px-2.5 py-0.5 text-caption font-semibold text-status-warning-fg">
          {t("listingPack.status.missing")}
        </span>
      </div>
      <div className="flex aspect-[4/3] w-full flex-col items-center justify-center gap-1 rounded-lg bg-neutral-bg3 p-4 text-center">
        <p className="text-body font-semibold text-neutral-fg1">{t("listingPack.missing.title")}</p>
        <p className="text-caption text-neutral-fg2">{missingReason(card.missingReason)}</p>
      </div>
      <div className="flex items-start gap-2 rounded-md bg-brand-subtle p-3">
        <Camera aria-hidden strokeWidth={ICON_STROKE} className="mt-0.5 size-4 shrink-0 text-brand-foreground" />
        <div className="min-w-0">
          <p className="text-caption font-semibold text-neutral-fg2">{t("listingPack.missing.tipTitle")}</p>
          <p className="text-body text-neutral-fg1">{retakeTip(card)}</p>
        </div>
      </div>
    </article>
  );
}
