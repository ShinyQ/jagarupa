import Link from "next/link";

import { ChevronLeft, Megaphone } from "lucide-react";
import { getTranslations } from "next-intl/server";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ProductDetail } from "@/components/library/product-detail";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { listLibraryAssets } from "@/lib/actions/library/assets.actions";
import { LIBRARY_SKU_ID_PATTERN } from "@/lib/actions/library/library.types";
import { listSkuClusters } from "@/lib/actions/library/skus.actions";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { studioProductHref } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";

export async function generateMetadata() {
  const t = await getTranslations("library.product");
  return { title: t("title") };
}

/** Product (SKU cluster) screen: rename, set cover, merge and split (FR-034). */
export default async function LibraryProductPage({
  params,
}: {
  params: Promise<{ skuId: string }>;
}) {
  const { skuId } = await params;
  const t = await getTranslations("library.product");
  const tl = await getTranslations("library");
  const valid = LIBRARY_SKU_ID_PATTERN.test(skuId);
  const [ctx, skus, members] = await Promise.all([
    getTenantContext(),
    listSkuClusters(),
    valid
      ? listLibraryAssets({ skuClusterId: skuId, limit: 60 })
      : Promise.resolve(null),
  ]);

  const backHref = "/app/library?view=product";
  const back = (
    <Link
      href={backHref}
      className="-ml-1.5 inline-flex min-h-11 w-fit items-center gap-1 rounded-md pr-2 pl-0.5 text-body font-semibold text-neutral-fg2 outline-hidden focus-ring transition-colors duration-150 ease-jr hover:text-neutral-fg1 motion-reduce:transition-none md:min-h-9"
    >
      <ChevronLeft aria-hidden strokeWidth={ICON_STROKE} className="size-5" />
      {t("back")}
    </Link>
  );

  const product = skus.ok
    ? skus.data.find((sku) => sku.id === skuId)
    : undefined;
  if (!ctx.ok || !skus.ok || !product || !members?.ok) {
    return (
      <PageContainer>
        {back}
        <ErrorState
          title={skus.ok && !product ? t("notFound") : t("loadError")}
          description={tl("errorHint")}
          className="mt-4 rounded-lg border border-neutral-stroke2 bg-card"
        />
      </PageContainer>
    );
  }

  const canEdit =
    ctx.data.permissions.includes("library.write") ||
    ctx.data.roles.includes("owner");

  return (
    <PageContainer>
      <PageHeader
        back={{ href: backHref, label: t("back") }}
        title={product.name}
        actions={
          <Link
            href={studioProductHref(skuId)}
            className={cn(
              buttonVariants({ variant: "primary", size: "lg" }),
              "w-full sm:w-auto",
            )}
          >
            <Megaphone aria-hidden />
            {t("makePromo")}
          </Link>
        }
        description={t("count", { count: product.memberCount })}
        meta={
          <>
            <Badge appearance="tint" color="neutral">
              {product.source === "user" ? t("sourceUser") : t("sourceAi")}
            </Badge>
            {(product.variants ?? []).map((variant) => (
              <Badge key={variant} appearance="outline" color="neutral">
                {variant}
              </Badge>
            ))}
          </>
        }
      />
      <ProductDetail
        key={product.etag}
        product={product}
        others={skus.data.filter((sku) => sku.id !== product.id)}
        members={members.data.items}
        canEdit={canEdit}
      />
    </PageContainer>
  );
}
