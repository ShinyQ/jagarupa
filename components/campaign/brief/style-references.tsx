"use client";

import { useEffect, useState } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { GalleryVerticalEnd, ImageIcon, X } from "lucide-react";

import { MessageBar } from "@/components/ui/message-bar";
import { Switch } from "@/components/ui/switch";
import { Tag } from "@/components/ui/tag";
import { previewStyleMemory } from "@/lib/actions/campaign-library/style-memory.actions";
import { CAMPAIGNS_HREF, campaignHref } from "@/lib/nav/seller-menu";
import {
  MAX_STYLE_REFS,
  type StyleMemoryPreview,
  type StyleRefSource,
} from "@/lib/types/campaign-library";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const PREVIEW_DEBOUNCE_MS = 400;

/** A pinned style reference: an approved campaign base image (FR-041). */
export type PinnedStyleRef = { assetId: string; campaignId: string; url: string };

export type StyleRefNotice = "prefilled" | "prefillMissing" | null;

type PreviewState = { key: string; value: StyleMemoryPreview | null };

function RefThumb({
  url,
  alt,
  source,
  campaignId,
  onRemove,
  removeLabel,
}: {
  url: string;
  alt: string;
  source: StyleRefSource;
  campaignId: string;
  onRemove?: () => void;
  removeLabel?: string;
}) {
  const t = useTranslations("studio.styleRefs");
  return (
    <li className="flex w-28 flex-col gap-1.5">
      <div className="relative aspect-square w-28 overflow-hidden rounded-md border border-neutral-stroke2 bg-neutral-bg3">
        {url ? (
          // Short-lived read link; next/image would cache it.
          <img
            src={url}
            alt={alt}
            loading="lazy"
            decoding="async"
            referrerPolicy="no-referrer"
            className="size-full object-cover"
          />
        ) : (
          <span
            role="img"
            aria-label={t("unavailable")}
            className="flex size-full items-center justify-center text-neutral-fg3"
          >
            <ImageIcon aria-hidden strokeWidth={ICON_STROKE} className="size-5" />
          </span>
        )}
        {onRemove ? (
          <button
            type="button"
            aria-label={removeLabel}
            onClick={onRemove}
            className="absolute top-0 right-0 inline-flex size-11 items-center justify-center text-neutral-fg1 outline-hidden focus-ring"
          >
            <span className="inline-flex size-7 items-center justify-center rounded-sm border border-border-strong bg-card hover:bg-subtle-hover active:bg-subtle-pressed">
              <X aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
            </span>
          </button>
        ) : null}
      </div>
      <Tag variant={source === "pinned" ? "brand" : "neutral"} className="self-start">
        {source === "pinned" ? t("pinned") : t("memory")}
      </Tag>
      {campaignId ? (
        <Link
          href={campaignHref(campaignId)}
          className="inline-flex min-h-11 items-center rounded-sm text-caption text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          {t("openCampaign")}
        </Link>
      ) : null}
    </li>
  );
}

/**
 * Style references of the Studio brief (FR-044, 011 T059): pinned campaign
 * base images ("Dipilih", at most 2, removable), the style memory preview
 * ("Dari kampanye sebelumnya"), the style memory toggle (on by default) and
 * the no-approved-campaigns note. Previews come from the api only.
 */
export function StyleReferences({
  brandId,
  skuId,
  occasion,
  channelIds,
  presetId,
  pins,
  onPinsChange,
  styleMemory,
  onStyleMemoryChange,
  notice,
}: {
  brandId: string;
  skuId: string | null;
  occasion: string;
  channelIds: string[];
  presetId: string;
  pins: PinnedStyleRef[];
  onPinsChange: (next: PinnedStyleRef[]) => void;
  styleMemory: boolean;
  onStyleMemoryChange: (next: boolean) => void;
  notice: StyleRefNotice;
}) {
  const t = useTranslations("studio.styleRefs");
  const [preview, setPreview] = useState<PreviewState | null>(null);
  const [failedKey, setFailedKey] = useState<string | null>(null);

  const pinnedIds = pins.map((p) => p.assetId);
  const needsPreview = styleMemory || pins.length > 0;
  const previewKey = needsPreview
    ? JSON.stringify({ brandId, skuId, occasion, channelIds, presetId, pinned: pinnedIds })
    : null;
  const current = previewKey !== null && preview?.key === previewKey ? preview.value : null;
  const loading = previewKey !== null && preview?.key !== previewKey && failedKey !== previewKey;
  const failed = previewKey !== null && failedKey === previewKey;

  useEffect(() => {
    if (previewKey === null) return;
    let cancelled = false;
    const timer = setTimeout(async () => {
      const query = JSON.parse(previewKey) as {
        brandId: string;
        skuId: string | null;
        occasion: string;
        channelIds: string[];
        presetId: string;
        pinned: string[];
      };
      const result = await previewStyleMemory({ ...query, skuId: query.skuId ?? "" });
      if (cancelled) return;
      if (result.ok) {
        setPreview({ key: previewKey, value: result.data });
        setFailedKey(null);
      } else {
        setFailedKey(previewKey);
      }
    }, PREVIEW_DEBOUNCE_MS);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [previewKey]);

  const pinnedUrl = new Map(
    (current?.refs ?? []).filter((r) => r.source === "pinned").map((r) => [r.assetId, r.url]),
  );
  const memoryRefs = styleMemory
    ? (current?.refs ?? []).filter((r) => r.source === "memory" && !pinnedIds.includes(r.assetId))
    : [];
  const noApproved = current?.reason === "no_approved_campaigns";
  const slotsFull = pins.length >= MAX_STYLE_REFS || current?.reason === "slots_full";

  return (
    <div className="flex flex-col gap-3">
      {notice ? (
        <MessageBar intent={notice === "prefilled" ? "info" : "warning"}>
          {t(notice)}
        </MessageBar>
      ) : null}

      <div className="flex flex-col gap-1">
        <Switch
          className="min-h-11"
          checked={styleMemory}
          label={t("toggle")}
          onChange={(e) => onStyleMemoryChange(e.target.checked)}
        />
        <p className="text-caption text-neutral-fg3">{t("toggleHint")}</p>
      </div>

      {pins.length > 0 || memoryRefs.length > 0 ? (
        <ul className="flex flex-wrap gap-3" aria-label={t("title")}>
          {pins.map((pin, index) => (
            <RefThumb
              key={pin.assetId}
              url={pinnedUrl.get(pin.assetId) ?? pin.url}
              alt={t("thumbAlt", { n: index + 1, source: t("pinned") })}
              source="pinned"
              campaignId={pin.campaignId}
              removeLabel={t("remove", { n: index + 1 })}
              onRemove={() => onPinsChange(pins.filter((p) => p.assetId !== pin.assetId))}
            />
          ))}
          {memoryRefs.map((ref, index) => (
            <RefThumb
              key={ref.assetId}
              url={ref.url}
              alt={t("thumbAlt", { n: pins.length + index + 1, source: t("memory") })}
              source="memory"
              campaignId={ref.campaignId}
            />
          ))}
        </ul>
      ) : !loading ? (
        <p className="text-body text-neutral-fg2">{t("empty")}</p>
      ) : null}

      {loading ? (
        <p role="status" className="text-caption text-neutral-fg3">
          {t("loading")}
        </p>
      ) : null}
      {failed ? <p className="text-caption text-neutral-fg2">{t("loadError")}</p> : null}
      {!styleMemory ? (
        <p className="text-caption text-neutral-fg2">{t("off")}</p>
      ) : noApproved && pins.length === 0 ? (
        <p className="text-caption text-neutral-fg2">{t("noApproved")}</p>
      ) : slotsFull ? (
        <p className="text-caption text-neutral-fg2">{t("slotsFull")}</p>
      ) : null}

      {pins.length < MAX_STYLE_REFS ? (
        <Link
          href={CAMPAIGNS_HREF}
          className="inline-flex min-h-11 items-center gap-1.5 self-start rounded-sm text-body text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          <GalleryVerticalEnd aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
          {t("browse")}
        </Link>
      ) : null}
    </div>
  );
}
