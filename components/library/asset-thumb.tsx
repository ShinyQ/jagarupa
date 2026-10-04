import { EyeOff, ImageIcon } from "lucide-react";

import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { cn } from "@/lib/utils";

/**
 * Thumbnail through a short-lived read link (FR-038). Quarantined or missing
 * images show a neutral placeholder with a text label.
 */
export function AssetThumb({
  src,
  alt,
  hiddenLabel,
  missingLabel,
  hidden = false,
  className,
  checkerboard = false,
}: {
  src?: string | null;
  alt: string;
  /** Label shown when the image is hidden (quarantined). */
  hiddenLabel: string;
  /** Label shown when there is no image yet. Defaults to `hiddenLabel`. */
  missingLabel?: string;
  hidden?: boolean;
  className?: string;
  /** Render transparent images (logos) over a checkerboard. */
  checkerboard?: boolean;
}) {
  if (!src || hidden) {
    const Icon = hidden ? EyeOff : ImageIcon;
    const label = hidden ? hiddenLabel : (missingLabel ?? hiddenLabel);
    return (
      <div
        role="img"
        aria-label={label}
        className={cn(
          "flex aspect-square w-full flex-col items-center justify-center gap-1 bg-neutral-bg3 text-neutral-fg3",
          className,
        )}
      >
        <Icon aria-hidden strokeWidth={ICON_STROKE} className="size-6" />
        <span className="px-2 text-center text-caption">{label}</span>
      </div>
    );
  }
  return (
    <div
      className={cn(
        "relative aspect-square w-full overflow-hidden bg-neutral-bg3",
        className,
      )}
    >
      {checkerboard ? <Checkerboard /> : null}
      {/* Read links are short-lived blob URLs; next/image would cache them. */}
      <img
        src={src}
        alt={alt}
        loading="lazy"
        decoding="async"
        referrerPolicy="no-referrer"
        className="relative size-full object-cover"
      />
    </div>
  );
}

/** Flat two-tone checkerboard drawn with an SVG pattern (no gradients). */
export function Checkerboard({ className }: { className?: string }) {
  return (
    <svg
      aria-hidden
      className={cn("absolute inset-0 size-full", className)}
      xmlns="http://www.w3.org/2000/svg"
    >
      <defs>
        <pattern
          id="jr-checkerboard"
          width="16"
          height="16"
          patternUnits="userSpaceOnUse"
        >
          <rect width="16" height="16" className="fill-neutral-bg1" />
          <rect width="8" height="8" className="fill-neutral-bg5" />
          <rect x="8" y="8" width="8" height="8" className="fill-neutral-bg5" />
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill="url(#jr-checkerboard)" />
    </svg>
  );
}
