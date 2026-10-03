"use client";

import { type CSSProperties, type ReactNode, useId, useState } from "react";

import { ImageIcon } from "lucide-react";

import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { cn } from "@/lib/utils";

import { PresetBackdrop, WhiteBackdrop } from "./backdrops";
import { gradeFilter, hasGrain, presetLook } from "./preset-looks";

/** Product cutout read link with its normalized `[x, y, w, h]` box in the photo. */
export type SceneCutout = {
  url: string;
  box: [number, number, number, number];
};

// The product stands on the backdrop surface (y = 92 of the 4:5 canvas,
// 26.4% from the bottom of any frame). A photo is at most 56% of the frame
// width or 44% of its height; a cutout at most 50% wide or 46% tall.
const FLOOR = "26.4cqh";
const PHOTO_W = "min(56cqw, 44cqh)";

/**
 * The seller's product composited on the flat backdrop of a style preset,
 * with a CSS grade approximating the preset LUT and, for noisy presets, a
 * cheap SVG grain overlay (017 B4). With a cutout the product is cropped to
 * its box and stands on the surface; otherwise the cover photo sits there as
 * a print. `white` draws the plain white packshot of cutout-on-white
 * channels (no grade). The frame fills its parent; give the parent a size or
 * an aspect ratio.
 */
export function PresetScene({
  presetId,
  photoUrl,
  cutout = null,
  white = false,
  className,
}: {
  presetId: string;
  photoUrl: string | null;
  cutout?: SceneCutout | null;
  white?: boolean;
  className?: string;
}) {
  const grainId = useId();
  // Natural width / height of the cutout image (its box is normalized).
  const [natural, setNatural] = useState<{ url: string; ratio: number } | null>(null);
  const look = presetLook(presetId);
  const grain = !white && hasGrain(look.grade);

  let productWidth = PHOTO_W;
  let product: ReactNode;
  if (cutout) {
    const [x, y, w, h] = cutout.box;
    const ratio = natural?.url === cutout.url ? natural.ratio : 1;
    const aspect = (w * ratio) / h;
    productWidth = `min(50cqw, calc(46cqh * ${aspect.toFixed(4)}))`;
    product = (
      <span
        className="absolute left-1/2 -translate-x-1/2 overflow-hidden"
        style={{ width: productWidth, aspectRatio: aspect.toFixed(4), bottom: FLOOR }}
      >
        {/* Short-lived read link; next/image would cache it. */}
        <img
          src={cutout.url}
          alt=""
          loading="lazy"
          decoding="async"
          referrerPolicy="no-referrer"
          draggable={false}
          onLoad={(e) => {
            const img = e.currentTarget;
            if (img.naturalHeight > 0) {
              setNatural({ url: cutout.url, ratio: img.naturalWidth / img.naturalHeight });
            }
          }}
          className="absolute max-w-none"
          style={{
            width: `${(100 / w).toFixed(3)}%`,
            height: `${(100 / h).toFixed(3)}%`,
            left: `${((-x / w) * 100).toFixed(3)}%`,
            top: `${((-y / h) * 100).toFixed(3)}%`,
          }}
        />
      </span>
    );
  } else if (photoUrl) {
    product = (
      // Short-lived read link; next/image would cache it.
      <img
        src={photoUrl}
        alt=""
        loading="lazy"
        decoding="async"
        referrerPolicy="no-referrer"
        draggable={false}
        className="absolute left-1/2 -translate-x-1/2 object-contain object-bottom"
        style={{ width: PHOTO_W, height: `calc(${PHOTO_W} * 1.15)`, bottom: FLOOR }}
      />
    );
  } else {
    product = (
      <span
        className="absolute left-1/2 flex -translate-x-1/2 items-center justify-center rounded-md bg-white/70 text-espresso-500"
        style={{ width: PHOTO_W, height: PHOTO_W, bottom: FLOOR }}
      >
        <ImageIcon strokeWidth={ICON_STROKE} className="size-1/3" />
      </span>
    );
  }

  const shadow: CSSProperties = {
    width: `calc(${productWidth} * 0.92)`,
    height: `calc(${productWidth} * ${look.topDown ? 0.16 : 0.1})`,
    bottom: `calc(${FLOOR} - ${productWidth} * ${look.topDown ? 0.06 : 0.04})`,
  };

  return (
    <div
      aria-hidden
      className={cn("relative overflow-hidden [container-type:size]", className)}
      style={white ? undefined : { filter: gradeFilter(look.grade) }}
    >
      {white ? (
        <WhiteBackdrop className="absolute inset-0 size-full" />
      ) : (
        <PresetBackdrop presetId={presetId} className="absolute inset-0 size-full" />
      )}
      <span
        className={cn(
          "absolute left-1/2 -translate-x-1/2 rounded-[50%]",
          white ? "bg-black/10" : "bg-black/20",
        )}
        style={shadow}
      />
      {product}
      {grain ? (
        <svg className="pointer-events-none absolute inset-0 size-full opacity-25 mix-blend-multiply">
          <filter id={grainId}>
            <feTurbulence type="fractalNoise" baseFrequency="0.85" numOctaves="2" stitchTiles="stitch" />
            <feColorMatrix type="saturate" values="0" />
          </filter>
          <rect width="100%" height="100%" filter={`url(#${grainId})`} />
        </svg>
      ) : null}
    </div>
  );
}
