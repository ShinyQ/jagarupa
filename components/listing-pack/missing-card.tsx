"use client";

import Link from "next/link";

import { Camera, CircleSlash, Plus } from "lucide-react";

import { fixHref } from "@/components/guardian/guardian-model";
import type { PackCard } from "@/lib/types/listing-pack";

import { usePackText } from "./use-pack-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** Channel without a file: the reason and a retake tip (FR-047). */
export function MissingCard({ card, ratio }: { card: PackCard; ratio?: string }) {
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
      <div
        className="flex w-full flex-col items-center justify-center gap-1 rounded-lg bg-neutral-bg3 p-4 text-center"
        style={{ aspectRatio: ratio ?? "4 / 3" }}
      >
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

/**
 * A channel chosen in the brief that this run's pack does not carry (017 B5):
 * the frame at the channel's real ratio, "Not made in this run" and a link to
 * the brief at the channel step to make it next time. Display only.
 */
export function NotMadeCard({
  runId,
  channelId,
  ratio,
}: {
  runId: string;
  channelId: string;
  ratio: string;
}) {
  const { t, channelLabel } = usePackText();
  const label = channelLabel({ channelId, labelKey: `channels.label.${channelId}` });
  return (
    <article
      aria-label={label}
      data-channel-id={channelId}
      data-not-made="true"
      className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4"
    >
      <div className="flex flex-wrap items-center gap-2">
        <h3 className="min-w-0 flex-1 text-subtitle font-semibold text-neutral-fg1">{label}</h3>
        <span className="rounded-full bg-neutral-bg3 px-2.5 py-0.5 text-caption font-semibold text-neutral-fg2">
          {t("listingPack.notMade.badge")}
        </span>
      </div>
      <div
        className="flex w-full flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-neutral-stroke1 bg-neutral-bg2 p-4 text-center"
        style={{ aspectRatio: ratio }}
      >
        <CircleSlash aria-hidden strokeWidth={ICON_STROKE} className="size-6 text-neutral-fg3" />
        <p className="text-body font-semibold text-neutral-fg1">{t("listingPack.notMade.title")}</p>
        <p className="max-w-[16rem] text-caption text-neutral-fg2">{t("listingPack.notMade.body")}</p>
      </div>
      <Link
        href={fixHref(runId, 2)}
        className="inline-flex min-h-11 items-center gap-1.5 self-start rounded-md px-1 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
      >
        <Plus aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
        {t("listingPack.notMade.action")}
      </Link>
    </article>
  );
}
