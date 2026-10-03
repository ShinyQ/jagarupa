"use client";

import { type ReactNode, useEffect, useState } from "react";

import { useTranslations } from "next-intl";

import { ImageIcon } from "lucide-react";

import { getAssetLink } from "@/lib/actions/listing-pack/listing-pack.actions";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** Refresh a read link this long before it expires (links live 15 minutes). */
const EXPIRY_MARGIN_MS = 60_000;
const previewCache = new Map<string, { url: string; expiresAt: number }>();

function cachedUrl(key: string): string | null {
  const hit = previewCache.get(key);
  return hit && hit.expiresAt - EXPIRY_MARGIN_MS > Date.now() ? hit.url : null;
}

type LinkState = { key: string; url: string | null };

/**
 * Composed file preview at its true aspect ratio through a `preview` read
 * link from the Server Action (never a blob path). Previews are visible
 * before approval (FR-049). Children (the safe-zone overlay) sit on top.
 */
export function PackPreview({
  runId,
  composedAssetId,
  width,
  height,
  alt,
  className,
  sizes = "(min-width: 768px) 33vw, 100vw",
  children,
}: {
  runId: string;
  composedAssetId: string;
  width: number;
  height: number;
  alt: string;
  className?: string;
  sizes?: string;
  children?: ReactNode;
}) {
  const t = useTranslations("listingPack.card");
  const key = `${runId}:${composedAssetId}`;
  const [link, setLink] = useState<LinkState | null>(() => {
    const url = cachedUrl(key);
    return url ? { key, url } : null;
  });
  const [attempt, setAttempt] = useState(0);
  const current = link?.key === key ? link : null;
  const hasLink = current !== null;

  useEffect(() => {
    if (hasLink && attempt === 0) return;
    let cancelled = false;
    void getAssetLink(runId, composedAssetId, "preview").then((result) => {
      if (cancelled) return;
      if (result.ok) {
        previewCache.set(key, {
          url: result.data.url,
          expiresAt: Date.parse(result.data.expiresAt) || Date.now() + 10 * 60_000,
        });
        setLink({ key, url: result.data.url });
      } else {
        setLink({ key, url: null });
      }
    });
    return () => {
      cancelled = true;
    };
  }, [runId, composedAssetId, key, attempt, hasLink]);

  function onError() {
    previewCache.delete(key);
    if (attempt < 1) setAttempt((n) => n + 1);
    else setLink({ key, url: null });
  }

  return (
    <div
      className={cn(
        "relative w-full overflow-hidden rounded-lg bg-neutral-bg3",
        className,
      )}
      style={{ aspectRatio: `${Math.max(1, width)} / ${Math.max(1, height)}` }}
    >
      {current === null ? (
        <>
          <span aria-hidden className="absolute inset-0 skeleton-shimmer" />
          <span className="sr-only" role="status">
            {t("loadingPreview")}
          </span>
        </>
      ) : current.url ? (
        // Read links are short-lived blob URLs; next/image would cache them.
        <img
          src={current.url}
          alt={alt}
          sizes={sizes}
          loading="lazy"
          decoding="async"
          referrerPolicy="no-referrer"
          onError={onError}
          className="size-full object-contain"
        />
      ) : (
        <div
          role="img"
          aria-label={t("previewUnavailable")}
          className="flex size-full flex-col items-center justify-center gap-1 p-2 text-neutral-fg3"
        >
          <ImageIcon aria-hidden strokeWidth={ICON_STROKE} className="size-6" />
          <span className="text-center text-caption">{t("previewUnavailable")}</span>
        </div>
      )}
      {current?.url ? children : null}
    </div>
  );
}
