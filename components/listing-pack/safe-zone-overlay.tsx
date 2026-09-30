"use client";

import type { SafeZone } from "@/lib/types/listing-pack";
import { cn } from "@/lib/utils";

import { usePackText } from "./use-pack-text";

/** Rectangle in file pixels. */
type Rect = { x: number; y: number; w: number; h: number };

/** Largest centred rectangle of `ratio` (width / height) inside the file. */
function centredRatio(width: number, height: number, ratio: number): Rect {
  let w = width;
  let h = w / ratio;
  if (h > height) {
    h = height;
    w = h * ratio;
  }
  return { x: (width - w) / 2, y: (height - h) / 2, w, h };
}

/**
 * Platform UI areas as fractions of the file (top band, bottom band, right
 * rail). Approximations of the in-app chrome that covers stories and reels.
 */
const UI_BANDS: Record<string, { top: number; bottom: number; right?: number }> = {
  story_ui_meta: { top: 0.13, bottom: 0.18 },
  story_ui_tiktok: { top: 0.08, bottom: 0.25, right: 0.12 },
  story_ui_wa: { top: 0.1, bottom: 0.14 },
};

function cropRects(cropId: string, width: number, height: number): Rect[] {
  switch (cropId) {
    case "ig_grid_3x4":
      return [centredRatio(width, height, 3 / 4)];
    case "reel_feed_1x1":
      return [centredRatio(width, height, 1)];
    case "meta_catalog_80":
      return [{ x: width * 0.1, y: height * 0.1, w: width * 0.8, h: height * 0.8 }];
    default: {
      const band = UI_BANDS[cropId];
      if (!band) return [];
      const rects: Rect[] = [
        { x: 0, y: 0, w: width, h: height * band.top },
        { x: 0, y: height * (1 - band.bottom), w: width, h: height * band.bottom },
      ];
      if (band.right) {
        const top = height * band.top;
        rects.push({
          x: width * (1 - band.right),
          y: top,
          w: width * band.right,
          h: height * (1 - band.bottom) - top,
        });
      }
      return rects;
    }
  }
}

function boxStyle(rect: Rect, width: number, height: number) {
  return {
    left: `${(rect.x / width) * 100}%`,
    top: `${(rect.y / height) * 100}%`,
    width: `${(rect.w / width) * 100}%`,
    height: `${(rect.h / height) * 100}%`,
  };
}

function Label({ children, className }: { children: string; className?: string }) {
  return (
    <span
      className={cn(
        "absolute top-0 left-0 max-w-full truncate rounded-br-[2px] border-r border-b px-1 text-[10px] leading-4 font-semibold",
        className,
      )}
    >
      {children}
    </span>
  );
}

/**
 * Draws the effective safe zone and the platform crops over the preview only
 * (FR-048): flat 1 px outlines with labels, scaled from file pixels. The file
 * itself never changes.
 */
export function SafeZoneOverlay({
  width,
  height,
  safeZone,
  platformCrops,
}: {
  width: number;
  height: number;
  safeZone?: SafeZone;
  platformCrops?: string[];
}) {
  const { t, cropLabel } = usePackText();
  if (width <= 0 || height <= 0) return null;
  const zone: Rect = safeZone
    ? {
        x: safeZone.left,
        y: safeZone.top,
        w: Math.max(0, width - safeZone.left - safeZone.right),
        h: Math.max(0, height - safeZone.top - safeZone.bottom),
      }
    : { x: 0, y: 0, w: width, h: height };

  return (
    <div aria-hidden data-testid="safe-zone-overlay" className="pointer-events-none absolute inset-0">
      <div
        className="absolute border border-primary"
        style={boxStyle(zone, width, height)}
      >
        <Label className="border-primary bg-primary text-primary-foreground">
          {t("listingPack.safeZone.zone")}
        </Label>
      </div>
      {(platformCrops ?? []).map((cropId) =>
        cropRects(cropId, width, height).map((rect, index) => (
          <div
            key={`${cropId}-${index}`}
            className="absolute border border-dashed border-status-warning-fg"
            style={boxStyle(rect, width, height)}
          >
            {index === 0 ? (
              <Label className="border-status-warning-fg bg-card text-status-warning-fg">
                {cropLabel(cropId)}
              </Label>
            ) : null}
          </div>
        )),
      )}
    </div>
  );
}
