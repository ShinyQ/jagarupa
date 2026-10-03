import Link from "next/link";

import { ArrowLeft } from "lucide-react";
import { getTranslations } from "next-intl/server";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ProductDetail } from "@/components/library/product-detail";
import { Badge } from "@/components/ui/badge";
import { ErrorState } from "@/components/ui/error-state";
import { listLibraryAssets } from "@/lib/actions/library/assets.actions";
import { LIBRARY_SKU_ID_PATTERN } from "@/lib/actions/library/library.types";
import { listSkuClusters } from "@/lib/actions/library/skus.actions";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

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

  const back = (
    <div>
      <Link
        href="/app/library?view=product"
        className="-ml-2 inline-flex min-h-11 items-center gap-1.5 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
      >
        <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
        {t("back")}
      </Link>
    </div>
  );

  const product = skus.ok
    ? skus.data.find((sku) => sku.id === skuId)
    : undefined;
  if (!ctx.ok || !skus.ok || !product || !members?.ok) {
    return (
      <PageContainer size="md">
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
    <PageContainer size="lg">
      {back}
      <PageHeader
        className="pt-1 md:pt-1"
        title={product.name}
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
