"use client";

import type { ReactNode } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { Check, ImagePlus, Type } from "lucide-react";

import { AssetThumb } from "@/components/library/asset-thumb";
import { buttonVariants } from "@/components/ui/button";
import type { KitSuggestions } from "@/lib/actions/brand/brand.types";
import { cn } from "@/lib/utils";

import { SetupStep } from "./setup-step";
import { ICON_STROKE, ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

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
        "relative flex w-full flex-col overflow-hidden rounded-lg bg-neutral-bg3 text-left focus-ring transition-[outline-color,background-color] duration-150 ease-jr disabled:cursor-not-allowed disabled:opacity-50 motion-reduce:transition-none",
        selected
          ? "outline-3 outline-offset-2 outline-primary"
          : "outline-hidden hover:bg-neutral-bg4 active:bg-neutral-bg5",
      )}
    >
      {children}
      {selected ? (
        <span className="absolute top-2 right-2 inline-flex size-7 items-center justify-center rounded-full bg-primary text-primary-foreground">
          <Check aria-hidden strokeWidth={ICON_STROKE_BOLD} className="size-4" />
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
    <>
      <SetupStep
        id="kit-logo-title"
        step={1}
        done={noLogo || !!logoAssetId}
        title={t("logoTitle")}
        hint={logos.length > 0 ? t("logoHint") : t("noLogoCandidates")}
      >
        <ul className="grid grid-cols-3 gap-3 sm:grid-cols-4 md:grid-cols-6">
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
              <span className="flex aspect-square flex-col items-center justify-center gap-1.5 p-2 text-center text-caption font-semibold text-neutral-fg1">
                <Type aria-hidden strokeWidth={ICON_STROKE} className="size-6 text-neutral-fg2" />
                {t("noLogo")}
              </span>
            </Tile>
          </li>
        </ul>
        {noLogo ? <p className="text-caption text-neutral-fg2">{t("noLogoHint")}</p> : null}
      </SetupStep>

      <SetupStep
        id="kit-products-title"
        step={2}
        done={productIds.length >= minProducts}
        title={t("productsTitle")}
        hint={t("productsHint", { min: minProducts, max: maxProducts })}
        aside={
          <span
            className="inline-flex h-7 items-center rounded-full bg-neutral-bg3 px-3 text-caption font-semibold text-neutral-fg1 tabular-nums"
            aria-live="polite"
          >
            {t("productsCount", { count: productIds.length, max: maxProducts })}
          </span>
        }
      >
        {missing > 0 ? (
          <div className="flex flex-wrap items-center gap-2 rounded-lg bg-status-warning-bg p-3">
            <p className="flex-1 text-body font-semibold text-status-warning-fg">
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
        <ul className="grid grid-cols-2 gap-x-3 gap-y-4 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5">
          {products.map((product) => {
            const selected = productIds.includes(product.assetId);
            const name = product.productName?.trim() || t("productFallback");
            return (
              <li key={product.assetId} className="flex min-w-0 flex-col gap-1.5">
                <Tile
                  selected={selected}
                  label={t("pickProduct", { name })}
                  disabled={!selected && full}
                  onClick={() => onToggleProduct(product.assetId)}
                >
                  <AssetThumb src={product.thumbUrl} alt="" hiddenLabel={name} />
                </Tile>
                <span aria-hidden className="truncate text-caption font-semibold text-neutral-fg1">
                  {name}
                </span>
              </li>
            );
          })}
        </ul>
      </SetupStep>
    </>
  );
}
