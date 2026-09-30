"use client";

import { useId } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { CheckCircle2, ImageIcon, TriangleAlert } from "lucide-react";

import type { ProductOption } from "@/lib/types/campaign";
import { cn } from "@/lib/utils";

const LIBRARY_PRODUCTS_HREF = "/app/library/products";

/** Exactly one product per run (FR-002); readiness comes from the options (FR-008). */
export function ProductPicker({
  products,
  thumbs,
  value,
  onChange,
  disabled = false,
}: {
  products: ProductOption[];
  /** Cover thumbnail read links by SKU cluster id (003 SkuCluster.coverThumb). */
  thumbs: Record<string, string | null>;
  value: string | null;
  onChange: (skuClusterId: string) => void;
  disabled?: boolean;
}) {
  const t = useTranslations("studio.product");
  const name = useId();
  const selected = products.find((p) => p.skuClusterId === value) ?? null;

  return (
    <div className="flex flex-col gap-2">
      <div
        role="radiogroup"
        aria-label={t("label")}
        className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4"
      >
        {products.map((product) => {
          const checked = product.skuClusterId === value;
          const thumb = thumbs[product.skuClusterId];
          return (
            <label
              key={product.skuClusterId}
              className={cn(
                "flex cursor-pointer flex-col overflow-hidden rounded-md border bg-card transition-colors duration-150 ease-fluent motion-reduce:transition-none has-[:focus-visible]:outline-2 has-[:focus-visible]:outline-offset-1 has-[:focus-visible]:outline-[hsl(var(--focus-stroke-inner))]",
                checked
                  ? "border-2 border-primary"
                  : "border-neutral-stroke2 hover:border-border-strong",
                disabled && "cursor-not-allowed",
              )}
            >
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
                    <ImageIcon aria-hidden strokeWidth={1.5} className="size-6" />
                  </span>
                )}
              </span>
              <span className="flex min-h-11 flex-col gap-0.5 px-2 py-1.5">
                <span className="line-clamp-2 text-body font-semibold text-neutral-fg1">
                  {product.name}
                </span>
                {product.cutoutReady ? (
                  <span className="inline-flex items-center gap-1 text-caption text-status-success-fg">
                    <CheckCircle2 aria-hidden strokeWidth={1.5} className="size-3.5" />
                    {t("ready")}
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-caption text-status-warning-fg">
                    <TriangleAlert aria-hidden strokeWidth={1.5} className="size-3.5" />
                    {t(`notReady.${product.notReadyReason ?? "cutout_missing"}`)}
                  </span>
                )}
              </span>
            </label>
          );
        })}
      </div>
      {selected && !selected.cutoutReady ? (
        <p className="text-caption text-neutral-fg2" role="status">
          {t("notReadyHint")}{" "}
          <Link
            href={`${LIBRARY_PRODUCTS_HREF}/${selected.skuClusterId}`}
            className="rounded-sm text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
          >
            {t("fixLink")}
          </Link>
        </p>
      ) : null}
    </div>
  );
}
