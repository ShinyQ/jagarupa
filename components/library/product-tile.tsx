import Link from "next/link";

import { ImagePlus, Megaphone } from "lucide-react";
import { useTranslations } from "next-intl";

import { ICON_STROKE } from "@/components/ui/icon-stroke";
import type { SkuCluster } from "@/lib/actions/library/library.types";
import { studioProductHref } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";

import { AssetThumb } from "./asset-thumb";

/**
 * Large 4:5 product tile: the cover photo leads, with the name and photo
 * count under it. The whole tile opens the product (stretched link); the
 * "Make promo" pill on the photo is its own link to the Studio.
 */
export function ProductTile({
  product,
  showPromo = true,
  className,
}: {
  product: SkuCluster;
  showPromo?: boolean;
  className?: string;
}) {
  const t = useTranslations("library");
  return (
    <div className={cn("group relative flex w-full flex-col gap-2", className)}>
      <div className="relative overflow-hidden rounded-lg bg-neutral-bg3 transition-opacity duration-150 ease-jr group-hover:opacity-95 motion-reduce:transition-none">
        <AssetThumb
          src={product.coverThumb}
          alt={t("product.coverAlt", { name: product.name })}
          hiddenLabel={t("product.noCover")}
          className="aspect-[4/5]"
        />
        {showPromo ? (
          <Link
            href={studioProductHref(product.id)}
            aria-label={t("product.makePromoFor", { name: product.name })}
            className="absolute bottom-2 left-2 z-10 inline-flex min-h-11 items-center gap-1.5 rounded-full border border-neutral-stroke2 bg-card px-3.5 text-caption font-semibold text-neutral-fg1 outline-hidden focus-ring transition-colors duration-150 ease-jr hover:border-transparent hover:bg-clay-500 hover:text-white active:bg-clay-600 motion-reduce:transition-none"
          >
            <Megaphone
              aria-hidden
              strokeWidth={ICON_STROKE}
              className="size-4 shrink-0"
            />
            {t("product.makePromo")}
          </Link>
        ) : null}
      </div>
      <div className="flex min-w-0 flex-col gap-0.5 px-0.5">
        <Link
          href={`/app/library/products/${product.id}`}
          aria-label={t("product.open", { name: product.name })}
          className="truncate rounded-sm text-body font-semibold text-neutral-fg1 outline-hidden group-hover:underline after:absolute after:inset-0 after:rounded-lg focus-visible:after:outline-2 focus-visible:after:outline-offset-2 focus-visible:after:outline-[hsl(var(--focus-stroke-inner))] focus-visible:after:outline-solid"
        >
          {product.name}
        </Link>
        <p className="truncate text-caption text-neutral-fg3 tabular-nums">
          {t("product.count", { count: product.memberCount })}
          {product.variants?.length
            ? ` · ${product.variants.join(", ")}`
            : null}
        </p>
      </div>
    </div>
  );
}

/** Dashed 4:5 tile that leads to the upload screen (fills a short products row). */
export function AddProductTile({ className }: { className?: string }) {
  const t = useTranslations("library");
  return (
    <Link
      href="/app/library/upload"
      className={cn(
        "group flex w-full flex-col gap-2 rounded-lg outline-hidden focus-ring",
        className,
      )}
    >
      <span className="flex aspect-[4/5] w-full flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed border-neutral-stroke1 bg-card px-4 text-center text-neutral-fg2 transition-colors duration-150 ease-jr group-hover:border-clay-500 group-hover:text-brand-foreground motion-reduce:transition-none">
        <ImagePlus aria-hidden strokeWidth={ICON_STROKE} className="size-7" />
        <span className="text-body font-semibold">{t("product.addTitle")}</span>
        <span className="text-caption text-neutral-fg3">
          {t("product.addHint")}
        </span>
      </span>
    </Link>
  );
}
