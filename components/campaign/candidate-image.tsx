"use client";

import { type ReactNode, useEffect, useState } from "react";

import { useTranslations } from "next-intl";

import { ImageIcon } from "lucide-react";

import { getCandidateLink } from "@/lib/actions/campaign/detail.actions";
import { cn } from "@/lib/utils";

/** Refresh a read link this long before it expires (links live 15 minutes). */
const EXPIRY_MARGIN_MS = 60_000;

type CachedLink = { url: string; expiresAt: number };
const linkCache = new Map<string, CachedLink>();

function cached(key: string): string | null {
  const hit = linkCache.get(key);
  if (!hit || hit.expiresAt - EXPIRY_MARGIN_MS < Date.now()) return null;
  return hit.url;
}

type LinkState = { key: string; url: string | null };

/**
 * Candidate image through the candidate link action only (15-minute read
 * links after a tenant check); the blob `ref` from events is never used as a
 * URL. Links are cached per candidate until shortly before they expire.
 */
export function CandidateImage({
  runId,
  candidateId,
  alt,
  ratio = "1 / 1",
  className,
  imgClassName,
  children,
}: {
  runId: string;
  candidateId: string;
  alt: string;
  ratio?: string;
  className?: string;
  imgClassName?: string;
  /** Overlay content (findings), positioned over the image box. */
  children?: ReactNode;
}) {
  const t = useTranslations("contactSheet");
  const key = `${runId}:${candidateId}`;
  const [link, setLink] = useState<LinkState | null>(() => {
    const url = cached(key);
    return url ? { key, url } : null;
  });
  const [attempt, setAttempt] = useState(0);
  const current = link?.key === key ? link : null;
  const hasLink = current !== null;

  useEffect(() => {
    if (hasLink && attempt === 0) return;
    let cancelled = false;
    void getCandidateLink(runId, candidateId).then((result) => {
      if (cancelled) return;
      if (result.ok) {
        linkCache.set(key, {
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
  }, [runId, candidateId, key, attempt, hasLink]);

  function onError() {
    linkCache.delete(key);
    if (attempt < 1) setAttempt((n) => n + 1);
    else setLink({ key, url: null });
  }

  return (
    <div
      className={cn(
        "relative w-full overflow-hidden rounded-md border border-neutral-stroke2 bg-neutral-bg3",
        className,
      )}
      style={{ aspectRatio: ratio }}
    >
      {current === null ? (
        <>
          <span aria-hidden className="absolute inset-0 bg-neutral-bg4" />
          <span className="sr-only" role="status">
            {t("loadingImage")}
          </span>
        </>
      ) : current.url ? (
        // Read links are short-lived blob URLs; next/image would cache them.
        <img
          src={current.url}
          alt={alt}
          loading="lazy"
          decoding="async"
          referrerPolicy="no-referrer"
          onError={onError}
          className={cn("size-full object-contain", imgClassName)}
        />
      ) : (
        <div
          role="img"
          aria-label={t("imageUnavailable")}
          className="flex size-full flex-col items-center justify-center gap-1 p-2 text-neutral-fg3"
        >
          <ImageIcon aria-hidden strokeWidth={1.5} className="size-6" />
          <span className="text-center text-caption">{t("imageUnavailable")}</span>
        </div>
      )}
      {current?.url ? children : null}
    </div>
  );
}
