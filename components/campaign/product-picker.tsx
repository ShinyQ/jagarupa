"use client";

import { useId } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";

import { Check, CheckCircle2, ImageIcon, ImagePlus, TriangleAlert } from "lucide-react";

import type { ProductOption } from "@/lib/types/campaign";
import { libraryUploadHref } from "@/lib/nav/return-to";
import { cn } from "@/lib/utils";

import { FOCUS_RING_WITHIN } from "./form-bits";
import { ICON_STROKE, ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

const LIBRARY_PRODUCTS_HREF = "/app/library/products";

/**
 * Cover photo facts per product (017 B4), read on the server from the SKU
 * cluster and its cover asset: photo count, quality band, and the cutout
 * read link with its normalized `[x, y, w, h]` box for the style preview.
 */
export type ProductPhotoInfo = {
  count?: number;
  band?: "good" | "fair" | "poor" | null;
  cutoutUrl?: string | null;
  cutoutBox?: [number, number, number, number] | null;
};

/**
 * Exactly one product per run (FR-002); readiness comes from the options (FR-008).
 * Large 4:5 photo tiles (017 B4, at least 220px from sm): a readiness badge
 * on the photo (cutout ready, or why not), the photo count, a 3px clay
 * outline and check on the selected one; an optional last tile opens the
 * library upload.
 */
export function ProductPicker({
  products,
  thumbs,
  photos,
  value,
  onChange,
  disabled = false,
  showUploadTile = false,
}: {
  products: ProductOption[];
  /** Cover thumbnail read links by SKU cluster id (003 SkuCluster.coverThumb). */
  thumbs: Record<string, string | null>;
  /** Photo count and quality per product (shown on the tile when known). */
  photos?: Record<string, ProductPhotoInfo>;
  value: string | null;
  onChange: (skuClusterId: string) => void;
  disabled?: boolean;
  /** Adds an "Add photo" tile linking to the library upload. */
  showUploadTile?: boolean;
}) {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  // Upload returns to this brief on its first step (017 T032).
  const back = new URLSearchParams(searchParams.toString());
  back.set("step", "1");
  const uploadHref = libraryUploadHref(`${pathname}?${back.toString()}`);
  const t = useTranslations("studio.product");
  const tSteps = useTranslations("studio.steps");
  const name = useId();
  const selected = products.find((p) => p.skuClusterId === value) ?? null;

  return (
    <div className="flex flex-col gap-2">
      <div role="radiogroup" aria-label={t("label")} className="grid grid-cols-2 gap-3 stagger-in sm:grid-cols-[repeat(auto-fill,minmax(13.75rem,1fr))]">
        {products.map((product) => {
          const checked = product.skuClusterId === value;
          const thumb = thumbs[product.skuClusterId];
          const info = photos?.[product.skuClusterId];
          const count = info?.count ?? 0;
          const band = product.cutoutReady ? (info?.band ?? null) : null;
          const warn = !product.cutoutReady || band === "poor";
          return (
            <label
              key={product.skuClusterId}
              className={cn(
                "relative flex cursor-pointer flex-col overflow-hidden rounded-lg border bg-card transition-colors duration-150 ease-jr motion-reduce:transition-none",
                FOCUS_RING_WITHIN,
                checked
                  ? "border-primary"
                  : "border-neutral-stroke2 hover:border-border-strong",
                disabled && "cursor-not-allowed",
              )}
            >
              {checked ? (
                <>
                  <span
                    aria-hidden
                    className="pointer-events-none absolute inset-0 z-10 rounded-lg border-[3px] border-primary"
                  />
                  <span
                    aria-hidden
                    className="absolute top-2 right-2 z-10 flex size-7 items-center justify-center rounded-full bg-primary text-primary-foreground animate-reveal"
                  >
                    <Check strokeWidth={ICON_STROKE_BOLD} className="size-4" />
                  </span>
                </>
              ) : null}
              <input
                type="radio"
                className="sr-only"
                name={name}
                value={product.skuClusterId}
                checked={checked}
                disabled={disabled}
                onChange={() => onChange(product.skuClusterId)}
              />
              <span className="relative block aspect-[4/5] w-full bg-neutral-bg3">
                {thumb ? (
                  // Short-lived read link; next/image would cache it.
                  <img
                    src={thumb}
                    alt={t("coverAlt", { name: product.name })}
                    loading="lazy"
                    decoding="async"
                    referrerPolicy="no-referrer"
                    className="size-full object-cover"
                  />
                ) : (
                  <span className="flex size-full items-center justify-center text-neutral-fg3">
                    <ImageIcon aria-hidden strokeWidth={ICON_STROKE} className="size-8" />
                  </span>
                )}
                {/* Fixed light chip on the photo (does not invert with the theme). */}
                <span className="absolute bottom-2 left-2 inline-flex max-w-[calc(100%-1rem)] items-center gap-1 rounded-full bg-white px-2 py-0.5 text-caption font-semibold text-espresso">
                  {warn ? (
                    <TriangleAlert aria-hidden strokeWidth={ICON_STROKE} className="size-3.5 shrink-0 text-status-warning-strong" />
                  ) : (
                    <CheckCircle2 aria-hidden strokeWidth={ICON_STROKE} className="size-3.5 shrink-0 text-teal-600" />
                  )}
                  <span className="truncate">
                    {!product.cutoutReady
                      ? t(`notReady.${product.notReadyReason ?? "cutout_missing"}`)
                      : band
                        ? t(`quality.${band}`)
                        : t("ready")}
                  </span>
                </span>
              </span>
              <span className="flex min-h-11 flex-col justify-center gap-0.5 px-3 py-2">
                <span className="line-clamp-2 text-body font-semibold text-neutral-fg1">
                  {product.name}
                </span>
                {count > 1 ? (
                  <span className="text-caption text-neutral-fg3 tabular-nums">
                    {t("photoCount", { count })}
                  </span>
                ) : null}
              </span>
            </label>
          );
        })}
        {showUploadTile ? (
          <Link
            href={uploadHref}
            className="flex min-h-48 flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-border-strong bg-neutral-bg2 p-3 text-center text-neutral-fg2 outline-hidden transition-colors duration-150 ease-jr focus-ring hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed motion-reduce:transition-none"
          >
            <ImagePlus aria-hidden strokeWidth={ICON_STROKE} className="size-7" />
            <span className="text-body font-semibold">{tSteps("newPhoto")}</span>
            <span className="text-caption text-neutral-fg3">{tSteps("newPhotoHint")}</span>
          </Link>
        ) : null}
      </div>
      {selected && !selected.cutoutReady ? (
        <p className="text-caption text-neutral-fg2" role="status">
          {t("notReadyHint")}{" "}
          <Link
            href={`${LIBRARY_PRODUCTS_HREF}/${selected.skuClusterId}`}
            className="inline-flex min-h-11 items-center rounded-sm text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
          >
            {t("fixLink")}
          </Link>
        </p>
      ) : null}
    </div>
  );
}
