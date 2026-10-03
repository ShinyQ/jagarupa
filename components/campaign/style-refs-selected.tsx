"use client";

import { useEffect, useState } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { ImageOff } from "lucide-react";

import { Tag } from "@/components/ui/tag";
import { getLibraryAsset } from "@/lib/actions/library/assets.actions";
import { campaignHref } from "@/lib/nav/seller-menu";
import {
  ASSET_ID_PATTERN,
  type StyleRefSelectedSource,
  type StyleRefsSelectedData,
} from "@/lib/types/campaign";
import { CAMPAIGN_ID_PATTERN } from "@/lib/types/campaign-library";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const SOURCE_TAG: Record<StyleRefSelectedSource, "brand" | "teal" | "neutral"> = {
  pinned: "brand",
  memory: "teal",
  library_fallback: "neutral",
};

type ThumbState = { status: "loading" } | { status: "ready"; url: string } | { status: "gone" };

function StyleRefThumb({ assetId, alt }: { assetId: string; alt: string }) {
  const t = useTranslations("timeline.styleRefs");
  const [thumb, setThumb] = useState<ThumbState>({ status: "loading" });

  useEffect(() => {
    let cancelled = false;
    void getLibraryAsset(assetId).then((result) => {
      if (cancelled) return;
      const url = result.ok ? result.data.links?.thumb : null;
      setThumb(url ? { status: "ready", url } : { status: "gone" });
    });
    return () => {
      cancelled = true;
    };
  }, [assetId]);

  return (
    <div className="relative aspect-square w-20 overflow-hidden rounded-sm border border-neutral-stroke2 bg-neutral-bg3">
      {thumb.status === "ready" ? (
        // Short-lived read link; next/image would cache it.
        <img
          src={thumb.url}
          alt={alt}
          loading="lazy"
          decoding="async"
          referrerPolicy="no-referrer"
          className="size-full object-cover"
        />
      ) : thumb.status === "gone" ? (
        <span
          role="img"
          aria-label={t("unavailable")}
          className="flex size-full items-center justify-center text-neutral-fg3"
        >
          <ImageOff aria-hidden strokeWidth={ICON_STROKE} className="size-5" />
        </span>
      ) : null}
    </div>
  );
}

/**
 * Style references used by a campaign run and their source (FR-044, 011
 * T060), from `campaign.style_refs_selected`. Shared by the timeline and the
 * result view.
 */
export function StyleRefsSelected({
  data,
  showTitle = false,
}: {
  data: StyleRefsSelectedData;
  showTitle?: boolean;
}) {
  const t = useTranslations("timeline.styleRefs");
  const refs = [...(data.refs ?? [])]
    .filter((ref) => ASSET_ID_PATTERN.test(ref.assetId) && ref.source in SOURCE_TAG)
    .sort((a, b) => a.rank - b.rank);
  return (
    <div className="flex flex-col gap-2">
      {showTitle ? (
        <p className="text-body font-semibold text-neutral-fg1">{t("title")}</p>
      ) : null}
      {refs.length === 0 ? (
        <p className="text-caption text-neutral-fg2">{t("none")}</p>
      ) : (
        <ul className="flex flex-wrap gap-3">
          {refs.map((ref) => {
            const source = t(`source.${ref.source}`);
            return (
              <li key={`${ref.rank}-${ref.assetId}`} className="flex w-24 flex-col gap-1">
                <StyleRefThumb
                  assetId={ref.assetId}
                  alt={t("thumbAlt", { rank: ref.rank, source })}
                />
                <Tag variant={SOURCE_TAG[ref.source]} className="self-start">
                  <span className="truncate">{source}</span>
                </Tag>
                {ref.campaignId && CAMPAIGN_ID_PATTERN.test(ref.campaignId) ? (
                  <Link
                    href={campaignHref(ref.campaignId)}
                    className="inline-flex min-h-11 items-center rounded-sm text-caption text-brand-foreground outline-hidden focus-ring hover:underline"
                  >
                    {t("openCampaign")}
                  </Link>
                ) : null}
              </li>
            );
          })}
        </ul>
      )}
      {!data.styleMemory ? (
        <p className="text-caption text-neutral-fg3">{t("memoryOff")}</p>
      ) : null}
    </div>
  );
}
