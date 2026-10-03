import Link from "next/link";

import { ImagePlus, Search } from "lucide-react";
import { getTranslations } from "next-intl/server";

import {
  LibraryTabs,
  SEGMENT_WELL,
  segmentClass,
} from "@/components/campaign-library/library-tabs";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { AssetGrid } from "@/components/library/asset-grid";
import { AssetThumb } from "@/components/library/asset-thumb";
import { FilterSheet } from "@/components/library/filter-sheet";
import { LibraryEmptyState } from "@/components/library/library-empty-state";
import { buttonVariants } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import { listLibraryAssets } from "@/lib/actions/library/assets.actions";
import type { SkuCluster } from "@/lib/actions/library/library.types";
import { getLibraryLimits } from "@/lib/actions/library/limits.actions";
import { listSkuClusters } from "@/lib/actions/library/skus.actions";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { localizeError } from "@/lib/i18n/error-message";
import {
  activeFilterCount,
  type LibraryFilters,
  libraryHref,
  parseLibraryFilters,
  toListQuery,
  toSearchParams,
} from "@/lib/library/filters";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("library");
  return { title: t("title") };
}

type SearchParams = Promise<Record<string, string | string[] | undefined>>;

/** Library grid by category or by product with search and filters (FR-030 to FR-032). */
export default async function LibraryPage({
  searchParams,
}: {
  searchParams: SearchParams;
}) {
  const filters = parseLibraryFilters(await searchParams);
  const t = await getTranslations("library");
  const te = await getTranslations("errors");
  const byProduct = filters.view === "product";
  const grouped = !byProduct && !filters.q && filters.band !== "retake";
  const query = {
    ...toListQuery(filters),
    ...(grouped ? { groupBy: "category" as const } : {}),
  };

  const [ctx, skus, limits, page] = await Promise.all([
    getTenantContext(),
    listSkuClusters(),
    getLibraryLimits(),
    byProduct ? Promise.resolve(null) : listLibraryAssets(query),
  ]);
  if (!ctx.ok) return null;
  const canUpload =
    ctx.data.permissions.includes("library.write") ||
    ctx.data.roles.includes("owner");
  const products = skus.ok ? skus.data : [];
  const filtered = activeFilterCount(filters) > 0 || filters.q.length > 0;

  const hiddenParams = [...toSearchParams({ ...filters, q: "" }).entries()];

  const viewLink = (view: LibraryFilters["view"]) => {
    const active = filters.view === view;
    return (
      <Link
        href={libraryHref({ ...filters, view })}
        aria-current={active ? "page" : undefined}
        className={segmentClass(active)}
      >
        {t(`view.${view}`)}
      </Link>
    );
  };

  const items = page?.ok ? page.data.items : null;
  const libraryEmpty =
    !byProduct && !filtered && items !== null && items.length === 0;
  const showProductRow =
    !byProduct && !filtered && products.length > 0 && !!items?.length;

  return (
    <PageContainer size="xl">
      <PageHeader
        title={t("title")}
        description={t("description")}
        divider={false}
        actions={
          canUpload && !libraryEmpty ? (
            <Link
              href="/app/library/upload"
              className={cn(
                buttonVariants({ variant: "primary", size: "lg" }),
                "w-full sm:w-auto",
              )}
            >
              <ImagePlus aria-hidden />
              {t("addPhotos")}
            </Link>
          ) : undefined
        }
      />
      <LibraryTabs active="photos" />

      <div className="flex flex-col gap-3">
        {ctx.data.demo ? (
          <MessageBar intent="info" layout="multiline">
            {t("demoNotice")}
          </MessageBar>
        ) : null}

        <div className="flex flex-col gap-2 lg:flex-row lg:items-center">
          <form
            action="/app/library"
            method="get"
            role="search"
            className="flex min-w-0 flex-1 gap-2"
          >
            {hiddenParams.map(([key, value], index) => (
              <input
                key={`${key}-${index}`}
                type="hidden"
                name={key}
                value={value}
              />
            ))}
            <label htmlFor="library-q" className="sr-only">
              {t("search.label")}
            </label>
            <div className="relative min-w-0 flex-1">
              <Search
                aria-hidden
                strokeWidth={ICON_STROKE}
                className="pointer-events-none absolute top-1/2 left-3 size-[18px] -translate-y-1/2 text-neutral-fg3"
              />
              <input
                id="library-q"
                name="q"
                type="search"
                defaultValue={filters.q}
                maxLength={200}
                placeholder={t("search.placeholder")}
                className="h-11 w-full min-w-0 rounded-md border border-neutral-stroke1 bg-card pr-3 pl-10 text-body text-neutral-fg1 outline-hidden focus-ring placeholder:text-neutral-fg3 hover:border-border-strong"
              />
            </div>
            <button
              type="submit"
              className={buttonVariants({ variant: "outline" })}
            >
              {t("search.submit")}
            </button>
          </form>
          <div className="flex gap-2">
            <div
              role="group"
              aria-label={t("view.label")}
              className={cn(SEGMENT_WELL, "flex-1 lg:flex-none")}
            >
              {viewLink("category")}
              {viewLink("product")}
            </div>
            {!byProduct ? (
              <FilterSheet
                filters={filters}
                products={products.map((p) => ({ id: p.id, name: p.name }))}
              />
            ) : null}
          </div>
        </div>

        {limits.ok ? (
          <p className="text-caption text-neutral-fg3 tabular-nums">
            {t("limits", {
              active: limits.data.activeAssets,
              max: limits.data.maxActiveAssets,
              ingested: limits.data.ingested30Days,
              maxIngest: limits.data.maxIngestPer30Days,
            })}
          </p>
        ) : null}

        {filters.q ? (
          <div className="flex flex-wrap items-center gap-2 text-body text-neutral-fg2">
            <span>{t("search.results", { q: filters.q })}</span>
            <Link
              href={libraryHref({ ...filters, q: "" })}
              className="inline-flex min-h-11 items-center rounded-md px-1 font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
            >
              {t("search.clear")}
            </Link>
          </div>
        ) : null}
      </div>

      {showProductRow ? (
        <ProductRow
          products={products}
          seeAllHref={libraryHref({ ...filters, view: "product" })}
        />
      ) : null}

      <div className="mt-6">
        {byProduct ? (
          <ProductList products={products} failed={!skus.ok} />
        ) : !page ? null : !page.ok ? (
          <MessageBar
            intent={
              page.error.code === "SEARCH_UNAVAILABLE" ? "warning" : "error"
            }
            layout="multiline"
          >
            {page.error.code === "SEARCH_UNAVAILABLE"
              ? localizeError(te, page.error)
              : t("loadError")}
          </MessageBar>
        ) : page.data.items.length === 0 ? (
          filtered ? (
            <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2">
              {t("noResults")}
            </p>
          ) : (
            <LibraryEmptyState canUpload={canUpload} />
          )
        ) : (
          <AssetGrid
            key={JSON.stringify(query)}
            initialItems={page.data.items}
            initialCursor={page.data.nextCursor ?? null}
            groups={page.data.groups}
            query={query}
            grouped={grouped}
            showTips={
              filters.band === "retake" ||
              filters.band === "poor" ||
              filters.band === "fair"
            }
          />
        )}
      </div>
    </PageContainer>
  );
}

const PRODUCT_ROW_MAX = 6;

/** Photo card for one product (cover, name, variants, photo count). */
async function ProductCard({
  product,
  className,
}: {
  product: SkuCluster;
  className?: string;
}) {
  const t = await getTranslations("library");
  return (
    <Link
      href={`/app/library/products/${product.id}`}
      aria-label={t("product.open", { name: product.name })}
      className={cn(
        "group flex w-full flex-col gap-2 rounded-lg outline-hidden focus-ring",
        className,
      )}
    >
      <div className="overflow-hidden rounded-lg bg-neutral-bg3 transition-opacity duration-150 ease-jr group-hover:opacity-90 group-active:opacity-80 motion-reduce:transition-none">
        <AssetThumb
          src={product.coverThumb}
          alt={t("product.coverAlt", { name: product.name })}
          hiddenLabel={t("product.noCover")}
        />
      </div>
      <div className="flex min-w-0 flex-col gap-0.5 px-0.5">
        <p className="truncate text-body font-semibold text-neutral-fg1 group-hover:underline">
          {product.name}
        </p>
        {product.variants?.length ? (
          <p className="truncate text-caption text-neutral-fg2">
            {product.variants.join(", ")}
          </p>
        ) : null}
        <p className="text-caption text-neutral-fg3 tabular-nums">
          {t("product.count", { count: product.memberCount })}
        </p>
      </div>
    </Link>
  );
}

/** Products strip above the photos: scrolls sideways on phones, a grid from md. */
async function ProductRow({
  products,
  seeAllHref,
}: {
  products: SkuCluster[];
  seeAllHref: string;
}) {
  const t = await getTranslations("library");
  const shown = products.slice(0, PRODUCT_ROW_MAX);
  return (
    <section aria-labelledby="library-products" className="mt-6">
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h2 id="library-products" className="text-title3 text-neutral-fg1">
          {t("product.listTitle")}
        </h2>
        <Link
          href={seeAllHref}
          className="inline-flex min-h-11 items-center rounded-md px-1 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          {t("product.seeAll")}
        </Link>
      </div>
      <ul className="-mx-4 scrollbar-none flex snap-x gap-3 overflow-x-auto px-4 pb-1 md:mx-0 md:grid md:grid-cols-3 md:gap-4 md:overflow-visible md:px-0 lg:grid-cols-6">
        {shown.map((product) => (
          <li
            key={product.id}
            className="flex w-36 shrink-0 snap-start md:w-auto"
          >
            <ProductCard product={product} />
          </li>
        ))}
      </ul>
    </section>
  );
}

async function ProductList({
  products,
  failed,
}: {
  products: SkuCluster[];
  failed: boolean;
}) {
  const t = await getTranslations("library");
  if (failed) {
    return <MessageBar intent="error">{t("product.loadError")}</MessageBar>;
  }
  if (products.length === 0) {
    return (
      <p className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2">
        {t("product.empty")}
      </p>
    );
  }
  return (
    <ul className="grid grid-cols-2 gap-x-3 gap-y-5 sm:grid-cols-3 md:gap-x-4 lg:grid-cols-4 xl:grid-cols-5">
      {products.map((product) => (
        <li key={product.id} className="flex">
          <ProductCard product={product} />
        </li>
      ))}
    </ul>
  );
}
