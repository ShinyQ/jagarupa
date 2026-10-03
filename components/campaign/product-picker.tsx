"use client";

import { useId } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";

import { CheckCircle2, ImageIcon, ImagePlus, TriangleAlert } from "lucide-react";

import type { ProductOption } from "@/lib/types/campaign";
import { libraryUploadHref } from "@/lib/nav/return-to";
import { cn } from "@/lib/utils";

import { FOCUS_RING_WITHIN } from "./form-bits";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const LIBRARY_PRODUCTS_HREF = "/app/library/products";

/**
 * Exactly one product per run (FR-002); readiness comes from the options (FR-008).
 * Large photo grid (017): the selected photo carries a 3px clay outline; an
 * optional last tile opens the library upload.
 */
export function ProductPicker({
  products,
  thumbs,
  value,
  onChange,
  disabled = false,
  showUploadTile = false,
}: {
  products: ProductOption[];
  /** Cover thumbnail read links by SKU cluster id (003 SkuCluster.coverThumb). */
  thumbs: Record<string, string | null>;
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
      <div role="radiogroup" aria-label={t("label")} className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {products.map((product) => {
          const checked = product.skuClusterId === value;
          const thumb = thumbs[product.skuClusterId];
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
                <span
                  aria-hidden
                  className="pointer-events-none absolute inset-0 z-10 rounded-lg border-[3px] border-primary"
                />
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
              <span className="relative block aspect-square w-full bg-neutral-bg3">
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
                    <ImageIcon aria-hidden strokeWidth={ICON_STROKE} className="size-6" />
                  </span>
                )}
              </span>
              <span className="flex min-h-11 flex-col gap-0.5 px-3 py-2">
                <span className="line-clamp-2 text-body font-semibold text-neutral-fg1">
                  {product.name}
                </span>
                {product.cutoutReady ? (
                  <span className="inline-flex items-center gap-1 text-caption text-status-success-fg">
                    <CheckCircle2 aria-hidden strokeWidth={ICON_STROKE} className="size-3.5" />
                    {t("ready")}
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-caption text-status-warning-fg">
                    <TriangleAlert aria-hidden strokeWidth={ICON_STROKE} className="size-3.5" />
                    {t(`notReady.${product.notReadyReason ?? "cutout_missing"}`)}
                  </span>
                )}
              </span>
            </label>
          );
        })}
        {showUploadTile ? (
          <Link
            href={uploadHref}
            className="flex min-h-40 flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-border-strong bg-neutral-bg2 p-3 text-center text-neutral-fg2 outline-hidden transition-colors duration-150 ease-jr focus-ring hover:bg-subtle-hover hover:text-neutral-fg1 active:bg-subtle-pressed motion-reduce:transition-none"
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
