"use client";

import { useEffect, useState } from "react";

import { ImageIcon } from "lucide-react";
import { useTranslations } from "next-intl";

import { Skeleton } from "@/components/ui/skeleton";
import { getGenerationLink } from "@/lib/actions/images/generations.actions";
import type { GenerationLinkVariant } from "@/lib/types/images";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

type Source = { variant: GenerationLinkVariant; index?: number };

type LinkState =
  | { key: string; status: "ready"; url: string }
  | { key: string; status: "missing" };

function sourceKey(generationId: string, source: Source) {
  return `${generationId}:${source.variant}:${source.index ?? ""}`;
}

/**
 * Generated image through a short-lived read link (15 minutes). A partial
 * frame that is gone (replayed history, 404 or failed load) falls back to the
 * fitted final image.
 */
export function GenerationThumb({
  generationId,
  variant = "fit",
  index,
  alt,
  width,
  height,
  className,
}: {
  generationId: string;
  variant?: GenerationLinkVariant;
  index?: number;
  alt: string;
  width?: number;
  height?: number;
  className?: string;
}) {
  const t = useTranslations("images.generated");
  const [source, setSource] = useState<Source>({ variant, index });
  const [link, setLink] = useState<LinkState | null>(null);
  const key = sourceKey(generationId, source);

  useEffect(() => {
    let cancelled = false;
    void getGenerationLink(generationId, source.variant, source.index).then(
      (result) => {
        if (cancelled) return;
        if (result.ok) {
          setLink({ key, status: "ready", url: result.data.url });
        } else if (source.variant === "partial") {
          setSource({ variant: "fit" });
        } else {
          setLink({ key, status: "missing" });
        }
      },
    );
    return () => {
      cancelled = true;
    };
  }, [generationId, source, key]);

  const current = link?.key === key ? link : null;
  const aspectRatio = width && height ? `${width} / ${height}` : "1 / 1";

  function onImageError() {
    if (source.variant === "partial") setSource({ variant: "fit" });
    else setLink({ key, status: "missing" });
  }

  return (
    <div
      className={cn(
        "relative w-full max-w-60 overflow-hidden rounded-lg bg-neutral-bg3",
        className,
      )}
      style={{ aspectRatio }}
    >
      {current === null ? (
        <>
          <Skeleton className="absolute inset-0 rounded-none" />
          <span className="sr-only" role="status">
            {t("loadingImage")}
          </span>
        </>
      ) : current.status === "ready" ? (
        // Read links are short-lived blob URLs; next/image would cache them.
        <img
          src={current.url}
          alt={alt}
          loading="lazy"
          decoding="async"
          referrerPolicy="no-referrer"
          onError={onImageError}
          className="size-full object-contain"
        />
      ) : (
        <div
          role="img"
          aria-label={t("imageUnavailable")}
          className="flex size-full flex-col items-center justify-center gap-1 p-2 text-neutral-fg3"
        >
          <ImageIcon aria-hidden strokeWidth={ICON_STROKE} className="size-6" />
          <span className="text-center text-caption">
            {t("imageUnavailable")}
          </span>
        </div>
      )}
    </div>
  );
}
