"use client";

import { useState } from "react";

import { ImageIcon } from "lucide-react";

import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** Short-lived read link image (never cached by next/image); falls back to a neutral tile. */
export function EvalThumb({
  src,
  alt,
  fallbackLabel,
  className,
  fit = "cover",
}: {
  src: string | null | undefined;
  alt: string;
  fallbackLabel: string;
  className?: string;
  fit?: "cover" | "contain";
}) {
  const [broken, setBroken] = useState(false);
  return (
    <div
      className={cn(
        "relative flex shrink-0 items-center justify-center overflow-hidden rounded-lg bg-neutral-bg3",
        className,
      )}
    >
      {src && !broken ? (
        <img
          src={src}
          alt={alt}
          loading="lazy"
          decoding="async"
          referrerPolicy="no-referrer"
          onError={() => setBroken(true)}
          className={cn("size-full", fit === "cover" ? "object-cover" : "object-contain")}
        />
      ) : (
        <span role="img" aria-label={fallbackLabel} className="text-neutral-fg3">
          <ImageIcon aria-hidden strokeWidth={ICON_STROKE} className="size-5" />
        </span>
      )}
    </div>
  );
}
