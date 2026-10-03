"use client";

import { type ReactNode, useEffect, useRef, useState } from "react";

import { useTranslations } from "next-intl";

import { ImageIcon } from "lucide-react";

import { getCandidateLink } from "@/lib/actions/campaign/detail.actions";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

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

/** Fetch the read link a little before the image scrolls into view. */
const VIEWPORT_MARGIN = "200px";

/**
 * `sizes` per layout (CHK018): timeline thumbs are 96 px, contact sheet cells
 * half the column, result and focus panes one pane, the full view the dialog.
 */
export const CANDIDATE_SIZES = {
  timeline: "96px",
  grid: "(min-width: 768px) 25vw, 50vw",
  pane: "(min-width: 768px) 50vw, 100vw",
  full: "(min-width: 640px) 672px, 100vw",
} as const;
export type CandidateLayout = keyof typeof CANDIDATE_SIZES;

/** Visible (or near) once; stays true afterwards. Falls back to true without IntersectionObserver. */
function useNearViewport(eager: boolean) {
  const ref = useRef<HTMLDivElement | null>(null);
  const [near, setNear] = useState(eager);
  useEffect(() => {
    if (near) return;
    const node = ref.current;
    if (!node || typeof IntersectionObserver === "undefined") {
      setNear(true);
      return;
    }
    const observer = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setNear(true);
          observer.disconnect();
        }
      },
      { rootMargin: VIEWPORT_MARGIN },
    );
    observer.observe(node);
    return () => observer.disconnect();
  }, [near]);
  return { ref, near };
}

/**
 * Candidate image through the candidate link action only (15-minute read
 * links after a tenant check); the blob `ref` from events is never used as a
 * URL. Links are cached per candidate until shortly before they expire and
 * are only requested once the box is near the viewport (mobile data, CHK018),
 * except for the `full` layout, which is on screen when mounted.
 */
export function CandidateImage({
  runId,
  candidateId,
  alt,
  ratio = "1 / 1",
  className,
  imgClassName,
  layout = "grid",
  children,
}: {
  runId: string;
  candidateId: string;
  alt: string;
  /** CSS aspect ratio, or "auto" to follow the image once loaded (4:5 until then). */
  ratio?: string;
  className?: string;
  imgClassName?: string;
  /** Picks `sizes` and loading priority. */
  layout?: CandidateLayout;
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
  const [natural, setNatural] = useState<{ key: string; w: number; h: number } | null>(null);
  const eager = layout === "full";
  const { ref, near } = useNearViewport(eager);
  const current = link?.key === key ? link : null;
  const hasLink = current !== null;

  useEffect(() => {
    if (!near) return;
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
  }, [runId, candidateId, key, attempt, hasLink, near]);

  const autoRatio =
    natural?.key === key && natural.w > 0 && natural.h > 0 ? `${natural.w} / ${natural.h}` : "4 / 5";

  function onError() {
    linkCache.delete(key);
    if (attempt < 1) setAttempt((n) => n + 1);
    else setLink({ key, url: null });
  }

  return (
    <div
      ref={ref}
      className={cn(
        "relative w-full overflow-hidden rounded-lg bg-neutral-bg3",
        className,
      )}
      style={{ aspectRatio: ratio === "auto" ? autoRatio : ratio }}
    >
      {current === null ? (
        <>
          <span aria-hidden className="absolute inset-0 skeleton-shimmer" />
          <span className="sr-only" role="status">
            {t("loadingImage")}
          </span>
        </>
      ) : current.url ? (
        // Read links are short-lived blob URLs; next/image would cache them.
        <img
          src={current.url}
          alt={alt}
          sizes={CANDIDATE_SIZES[layout]}
          loading={eager ? "eager" : "lazy"}
          decoding="async"
          referrerPolicy="no-referrer"
          onError={onError}
          onLoad={
            ratio === "auto"
              ? (event) =>
                  setNatural({
                    key,
                    w: event.currentTarget.naturalWidth,
                    h: event.currentTarget.naturalHeight,
                  })
              : undefined
          }
          className={cn("size-full object-contain", imgClassName)}
        />
      ) : (
        <div
          role="img"
          aria-label={t("imageUnavailable")}
          className="flex size-full flex-col items-center justify-center gap-1 p-2 text-neutral-fg3"
        >
          <ImageIcon aria-hidden strokeWidth={ICON_STROKE} className="size-6" />
          <span className="text-center text-caption">{t("imageUnavailable")}</span>
        </div>
      )}
      {current?.url ? children : null}
    </div>
  );
}
