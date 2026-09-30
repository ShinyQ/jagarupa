"use client";

import type { ReactNode } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { Check, ImagePlus, Type } from "lucide-react";

import { AssetThumb } from "@/components/library/asset-thumb";
import { buttonVariants } from "@/components/ui/button";
import type { KitSuggestions } from "@/lib/actions/brand/brand.types";
import { cn } from "@/lib/utils";

function Tile({
  selected,
  label,
  disabled,
  onClick,
  children,
}: {
  selected: boolean;
  label: string;
  disabled?: boolean;
  onClick: () => void;
  children: ReactNode;
}) {
  const t = useTranslations("brand.setup");
  return (
    <button
      type="button"
      aria-pressed={selected}
      aria-label={label}
      disabled={disabled}
      onClick={onClick}
      className={cn(
        "relative flex w-full flex-col overflow-hidden rounded-md border bg-card text-left outline-hidden focus-ring transition-colors duration-100 disabled:cursor-not-allowed disabled:opacity-50",
        selected
          ? "border-2 border-primary"
          : "border-neutral-stroke2 hover:border-border-strong active:bg-neutral-bg2",
      )}
    >
      {children}
      {selected ? (
        <span className="absolute top-1.5 right-1.5 inline-flex size-6 items-center justify-center rounded-full bg-primary text-primary-foreground">
          <Check aria-hidden strokeWidth={2} className="size-4" />
          <span className="sr-only">{t("selected")}</span>
        </span>
      ) : null}
    </button>
  );
}

/** Logo and product pickers with the api pre-selection (FR-001 to FR-003). */
export function InputPicker({
  suggestions,
  logoAssetId,
  noLogo,
  productIds,
  onLogo,
  onNoLogo,
  onToggleProduct,
}: {
  suggestions: KitSuggestions;
  logoAssetId: string | null;
  noLogo: boolean;
  productIds: string[];
  onLogo: (assetId: string) => void;
  onNoLogo: () => void;
  onToggleProduct: (assetId: string) => void;
}) {
  const t = useTranslations("brand.setup");
  const logos = suggestions.candidates?.logos ?? [];
  const products = suggestions.candidates?.products ?? [];
  const { minProducts, maxProducts } = suggestions;
  const missing = Math.max(0, minProducts - suggestions.eligibleProductCount);
  const full = productIds.length >= maxProducts;

  return (
    <div className="flex flex-col gap-6">
      <section aria-labelledby="kit-logo-title" className="flex flex-col gap-2">
        <h2 id="kit-logo-title" className="text-subtitle font-semibold text-neutral-fg1">
          {t("logoTitle")}
        </h2>
        <p className="text-body text-neutral-fg2">
          {logos.length > 0 ? t("logoHint") : t("noLogoCandidates")}
        </p>
        <ul className="grid grid-cols-3 gap-2 sm:grid-cols-4 md:grid-cols-6">
          {logos.map((logo, i) => (
            <li key={logo.assetId}>
              <Tile
                selected={!noLogo && logoAssetId === logo.assetId}
                label={t("pickLogo", { n: i + 1 })}
                onClick={() => onLogo(logo.assetId)}
              >
                <AssetThumb
                  src={logo.thumbUrl}
                  alt=""
                  hiddenLabel={t("logoTitle")}
                  checkerboard
                />
              </Tile>
            </li>
          ))}
          <li>
            <Tile selected={noLogo} label={t("noLogo")} onClick={onNoLogo}>
              <span className="flex aspect-square flex-col items-center justify-center gap-1 bg-neutral-bg2 p-2 text-center text-caption text-neutral-fg1">
                <Type aria-hidden strokeWidth={1.5} className="size-6 text-neutral-fg2" />
                {t("noLogo")}
              </span>
            </Tile>
          </li>
        </ul>
        {noLogo ? <p className="text-caption text-neutral-fg2">{t("noLogoHint")}</p> : null}
      </section>

      <section aria-labelledby="kit-products-title" className="flex flex-col gap-2">
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <h2 id="kit-products-title" className="text-subtitle font-semibold text-neutral-fg1">
            {t("productsTitle")}
          </h2>
          <span className="text-caption text-neutral-fg2 tabular-nums" aria-live="polite">
            {t("productsCount", { count: productIds.length, max: maxProducts })}
          </span>
        </div>
        <p className="text-body text-neutral-fg2">
          {t("productsHint", { min: minProducts, max: maxProducts })}
        </p>
        {missing > 0 ? (
          <div className="flex flex-wrap items-center gap-2 rounded-md border border-status-warning-border bg-status-warning-bg p-3">
            <p className="flex-1 text-body text-status-warning-fg">
              {t("needMore", { n: missing })}
            </p>
            <Link
              href="/app/library/upload"
              className={cn(buttonVariants({ variant: "outline" }), "min-h-11")}
            >
              <ImagePlus aria-hidden />
              {t("uploadMore")}
            </Link>
          </div>
        ) : null}
        <ul className="grid grid-cols-3 gap-2 sm:grid-cols-4 md:grid-cols-5">
          {products.map((product) => {
            const selected = productIds.includes(product.assetId);
            const name = product.productName?.trim() || t("productFallback");
            return (
              <li key={product.assetId}>
                <Tile
                  selected={selected}
                  label={t("pickProduct", { name })}
                  disabled={!selected && full}
                  onClick={() => onToggleProduct(product.assetId)}
                >
                  <AssetThumb src={product.thumbUrl} alt="" hiddenLabel={name} />
                  <span className="truncate px-2 py-1 text-caption text-neutral-fg1">{name}</span>
                </Tile>
              </li>
            );
          })}
        </ul>
      </section>
    </div>
  );
}
