import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ImagePlus } from "lucide-react";

import { LibraryTabs } from "@/components/campaign-library/library-tabs";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { AssetGrid } from "@/components/library/asset-grid";
import { AssetThumb } from "@/components/library/asset-thumb";
import { FilterSheet } from "@/components/library/filter-sheet";
import { LibraryEmptyState } from "@/components/library/library-empty-state";
import { buttonVariants } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import { listLibraryAssets } from "@/lib/actions/library/assets.actions";
import { getLibraryLimits } from "@/lib/actions/library/limits.actions";
import type { SkuCluster } from "@/lib/actions/library/library.types";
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
        className={cn(
          "inline-flex min-h-11 flex-1 items-center justify-center px-4 text-body outline-hidden focus-ring transition-colors duration-100 sm:flex-none",
          active
            ? "bg-brand-subtle font-semibold text-brand-subtle-foreground"
            : "bg-card text-neutral-fg2 hover:bg-subtle-hover active:bg-subtle-pressed",
        )}
      >
        {t(`view.${view}`)}
      </Link>
    );
  };

  return (
    <PageContainer size="lg" className="pb-24 md:pb-6">
      <PageHeader
        title={t("title")}
        description={t("description")}
        actions={
          canUpload ? (
            <Link
              href="/app/library/upload"
              className={cn(
                buttonVariants({ variant: "primary", size: "lg" }),
                "hidden min-h-11 md:inline-flex",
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

        <div className="flex flex-col gap-2 md:flex-row md:items-center">
          <form
            action="/app/library"
            method="get"
            role="search"
            className="flex min-w-0 flex-1 gap-2"
          >
            {hiddenParams.map(([key, value], index) => (
              <input key={`${key}-${index}`} type="hidden" name={key} value={value} />
            ))}
            <label htmlFor="library-q" className="sr-only">
              {t("search.label")}
            </label>
            <input
              id="library-q"
              name="q"
              type="search"
              defaultValue={filters.q}
              maxLength={200}
              placeholder={t("search.placeholder")}
              className="min-h-11 min-w-0 flex-1 rounded-sm border border-neutral-stroke1 bg-card px-3 text-body text-neutral-fg1 outline-hidden placeholder:text-neutral-fg3 focus-ring hover:border-border-strong"
            />
            <button
              type="submit"
              className={cn(
                buttonVariants({ variant: "outline", size: "lg" }),
                "min-h-11",
              )}
            >
              {t("search.submit")}
            </button>
          </form>
          <div className="flex gap-2">
            <div
              role="group"
              aria-label={t("view.label")}
              className="flex flex-1 overflow-hidden rounded-sm border border-neutral-stroke1 md:flex-none"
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
              className="inline-flex min-h-11 items-center rounded-sm px-1 text-brand-foreground outline-hidden focus-ring hover:underline"
            >
              {t("search.clear")}
            </Link>
          </div>
        ) : null}
      </div>

      <div className="mt-5">
        {byProduct ? (
          <ProductList products={products} failed={!skus.ok} />
        ) : !page ? null : !page.ok ? (
          <MessageBar
            intent={page.error.code === "SEARCH_UNAVAILABLE" ? "warning" : "error"}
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

      {canUpload ? (
        <Link
          href="/app/library/upload"
          className={cn(
            buttonVariants({ variant: "primary", size: "lg" }),
            "fixed right-4 bottom-[calc(4.5rem+env(safe-area-inset-bottom))] z-20 min-h-12 rounded-lg border border-primary-pressed md:hidden",
          )}
        >
          <ImagePlus aria-hidden />
          {t("addPhotos")}
        </Link>
      ) : null}
    </PageContainer>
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
    <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4 xl:grid-cols-5">
      {products.map((product) => (
        <li key={product.id} className="flex">
          <Link
            href={`/app/library/products/${product.id}`}
            aria-label={t("product.open", { name: product.name })}
            className="flex w-full flex-col overflow-hidden rounded-lg border border-neutral-stroke2 bg-card outline-hidden focus-ring hover:border-border-strong active:bg-neutral-bg2"
          >
            <AssetThumb
              src={product.coverThumb}
              alt={t("product.coverAlt", { name: product.name })}
              hiddenLabel={t("product.noCover")}
            />
            <div className="flex min-w-0 flex-col gap-0.5 p-2">
              <p className="truncate text-body font-semibold text-neutral-fg1">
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
        </li>
      ))}
    </ul>
  );
}
