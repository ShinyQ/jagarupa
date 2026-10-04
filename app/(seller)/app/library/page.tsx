import Link from "next/link";

import { ArrowRight, ImagePlus, Search } from "lucide-react";
import { getTranslations } from "next-intl/server";

import {
  LibraryTabs,
  SEGMENT_WELL,
  segmentClass,
} from "@/components/campaign-library/library-tabs";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { AssetGrid } from "@/components/library/asset-grid";
import { FilterSheet } from "@/components/library/filter-sheet";
import { LibraryEmptyState } from "@/components/library/library-empty-state";
import { AddProductTile, ProductTile } from "@/components/library/product-tile";
import { QuotaMeter } from "@/components/library/quota-meter";
import { buttonVariants } from "@/components/ui/button";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { MessageBar } from "@/components/ui/message-bar";
import { NoticeChip } from "@/components/ui/notice-chip";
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
    <PageContainer>
      <PageHeader
        title={t("title")}
        description={t("description")}
        compact
        className="max-sm:[&>div]:flex-row max-sm:[&>div]:items-start"
        meta={
          ctx.data.demo || limits.ok ? (
            <>
              {ctx.data.demo ? (
                <NoticeChip title={t("demoNotice")}>{t("demoChip")}</NoticeChip>
              ) : null}
              {limits.ok ? <QuotaMeter limits={limits.data} /> : null}
            </>
          ) : undefined
        }
        actions={
          canUpload && !libraryEmpty ? (
            <Link
              href="/app/library/upload"
              className={cn(
                buttonVariants({ variant: "primary" }),
                "px-3.5 sm:h-12 sm:px-5 sm:text-subtitle",
              )}
            >
              <ImagePlus aria-hidden />
              <span className="sm:hidden">{t("addShort")}</span>
              <span className="hidden sm:inline">{t("addPhotos")}</span>
            </Link>
          ) : undefined
        }
      />
      <LibraryTabs active="photos" />

      <div className="flex flex-col gap-3">
        <div className="flex flex-col gap-2 md:flex-row md:items-center">
          <form
            action="/app/library"
            method="get"
            role="search"
            className="relative min-w-0 flex-1"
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
            <Search
              aria-hidden
              strokeWidth={ICON_STROKE}
              className="pointer-events-none absolute top-1/2 left-3.5 size-[18px] -translate-y-1/2 text-neutral-fg3"
            />
            <input
              id="library-q"
              name="q"
              type="search"
              defaultValue={filters.q}
              maxLength={200}
              placeholder={t("search.placeholder")}
              className="h-11 w-full min-w-0 rounded-full border border-neutral-stroke2 bg-card pr-12 pl-10 text-body text-neutral-fg1 outline-hidden focus-ring placeholder:text-neutral-fg3 hover:border-border-strong [&::-webkit-search-cancel-button]:hidden"
            />
            <button
              type="submit"
              aria-label={t("search.submit")}
              title={t("search.submit")}
              className="group/submit absolute inset-y-0 right-0 flex w-11 items-center justify-center rounded-full outline-hidden focus-ring"
            >
              <span className="flex size-8 items-center justify-center rounded-full bg-neutral-bg3 text-neutral-fg1 transition-colors duration-150 ease-jr group-hover/submit:bg-clay-500 group-hover/submit:text-white motion-reduce:transition-none">
                <ArrowRight
                  aria-hidden
                  strokeWidth={ICON_STROKE}
                  className="size-4"
                />
              </span>
            </button>
          </form>
          <div className="flex gap-2">
            <div
              role="group"
              aria-label={t("view.label")}
              className={cn(SEGMENT_WELL, "flex-1 md:w-fit md:flex-none")}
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
          canUpload={canUpload}
          seeAllHref={libraryHref({ ...filters, view: "product" })}
        />
      ) : null}

      <div className="mt-6 md:mt-8">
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
/** Below this many products the row ends with an "add a product" tile. */
const PRODUCT_ROW_FILL = 5;

/**
 * Products row above the photos: large 4:5 tiles in a sideways snap
 * scroller on phones, a 5 to 6 column grid (tiles of at least 200px) from md.
 */
async function ProductRow({
  products,
  canUpload,
  seeAllHref,
}: {
  products: SkuCluster[];
  canUpload: boolean;
  seeAllHref: string;
}) {
  const t = await getTranslations("library");
  const shown = products.slice(0, PRODUCT_ROW_MAX);
  const showAdd = canUpload && shown.length < PRODUCT_ROW_FILL;
  return (
    <section aria-labelledby="library-products" className="mt-5 md:mt-6">
      <div className="mb-2 flex items-center justify-between gap-3">
        <h2
          id="library-products"
          className="flex items-baseline gap-2 text-title3 text-neutral-fg1"
        >
          {t("product.listTitle")}
          <span className="font-sans text-caption font-medium tracking-normal text-neutral-fg3 tabular-nums">
            {t("product.total", { count: products.length })}
          </span>
        </h2>
        <Link
          href={seeAllHref}
          className="inline-flex min-h-11 items-center rounded-md px-1 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          {t("product.seeAll")}
        </Link>
      </div>
      <ul className="-mx-4 scrollbar-none flex snap-x snap-mandatory scroll-px-4 gap-3 overflow-x-auto px-4 pb-1 md:mx-0 md:grid md:scroll-px-0 md:grid-cols-[repeat(auto-fill,minmax(200px,1fr))] md:gap-4 md:overflow-visible md:px-0">
        {shown.map((product) => (
          <li
            key={product.id}
            className="flex w-[200px] shrink-0 snap-start md:w-auto"
          >
            <ProductTile product={product} />
          </li>
        ))}
        {showAdd ? (
          <li className="flex w-[200px] shrink-0 snap-start md:w-auto">
            <AddProductTile />
          </li>
        ) : null}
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
    <ul className="grid grid-cols-2 gap-x-3 gap-y-5 sm:grid-cols-[repeat(auto-fill,minmax(200px,1fr))] md:gap-x-4">
      {products.map((product) => (
        <li key={product.id} className="flex">
          <ProductTile product={product} />
        </li>
      ))}
    </ul>
  );
}
