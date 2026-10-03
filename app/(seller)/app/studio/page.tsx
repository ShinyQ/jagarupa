import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { CalendarRange, History, ImageIcon, MoreHorizontal, Palette } from "lucide-react";

import { type BriefStyleRefs, BriefFormUmkm } from "@/components/campaign/brief-form-umkm";
import type { ProductPhotoInfo } from "@/components/campaign/product-picker";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { MessageBar } from "@/components/ui/message-bar";
import { getRevisionPrefill } from "@/lib/actions/approval/approval.actions";
import { getBrand } from "@/lib/actions/brand/brand.actions";
import { getCampaignRun } from "@/lib/actions/campaign/detail.actions";
import { previewStyleMemory } from "@/lib/actions/campaign-library/style-memory.actions";
import { getCampaignOptions } from "@/lib/actions/campaign/options.actions";
import { getEngineCatalog } from "@/lib/actions/images/catalog.actions";
import { getLibraryAsset } from "@/lib/actions/library/assets.actions";
import { getPlannerCalendar } from "@/lib/actions/planner/get-calendar";
import { listSkuClusters } from "@/lib/actions/library/skus.actions";
import { RUN_ID_PATTERN } from "@/lib/actions/runs/runs.types";
import { LIBRARY_SKU_ID_PATTERN } from "@/lib/actions/library/library.types";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { PLANNER_HREF, STUDIO_REPLAYS_HREF } from "@/lib/nav/seller-menu";
import { revisionChipLabelKey } from "@/lib/approval/revision-chips";
import { APPROVAL_ID_PATTERN } from "@/lib/types/approval";
import { todayInJakarta } from "@/lib/campaign/brief-payload";
import { ASSET_ID_PATTERN, type ProductOption } from "@/lib/types/campaign";
import type { CalendarView } from "@/lib/types/planner";

export async function generateMetadata() {
  const t = await getTranslations("studio");
  return { title: t("title") };
}

/**
 * Resolves "Pakai gayanya" (`?styleRef=<baseAssetId>`, 011 T059) on the server:
 * the pin is kept only when the api returns it as an eligible pinned reference.
 */
async function resolveStyleRefs(styleRef: string | null): Promise<BriefStyleRefs | null> {
  const brand = await getBrand();
  const brandId = brand.ok ? brand.data.brandId : null;
  if (!brandId) return null;
  if (!styleRef) return { brandId, initialPins: [], notice: null };
  const preview = await previewStyleMemory({ brandId, pinned: [styleRef] });
  const pinned = preview.ok
    ? preview.data.refs.find((r) => r.source === "pinned" && r.assetId === styleRef)
    : undefined;
  return pinned
    ? {
        brandId,
        initialPins: [{ assetId: pinned.assetId, campaignId: pinned.campaignId, url: pinned.url }],
        notice: "prefilled",
      }
    : { brandId, initialPins: [], notice: "prefillMissing" };
}

/**
 * Occasions of the upcoming planner moments, soonest first (017 B4): the
 * Studio preselects the first one on a fresh brief and ranks the occasion
 * chips with the rest. Empty when the planner calendar is unavailable.
 */
function upcomingOccasionsOf(calendar: CalendarView | null): string[] {
  if (!calendar) return [];
  const today = todayInJakarta();
  const seen = new Set<string>();
  return calendar.occurrences
    .filter(
      (o) =>
        o.date !== null &&
        (o.endDate ?? o.date) >= today &&
        o.occasion !== "none" &&
        o.occasion !== "local_event",
    )
    .sort((a, b) => (a.date ?? "").localeCompare(b.date ?? ""))
    .map((o) => o.occasion)
    .filter((id) => (seen.has(id) ? false : (seen.add(id), true)));
}

/** Cover assets read for the product tiles and style previews (017 B4). */
const COVER_READS = 12;

/**
 * Quality band and cutout link of each product's cover photo (017 B4), read
 * in parallel for the first products; a failed read only drops the extras.
 */
async function coverPhotos(
  products: ProductOption[],
): Promise<Record<string, ProductPhotoInfo>> {
  const reads = await Promise.all(
    products.slice(0, COVER_READS).map(async (p) => {
      if (!ASSET_ID_PATTERN.test(p.coverAssetId)) return null;
      const asset = await getLibraryAsset(p.coverAssetId);
      if (!asset.ok) return null;
      const box = asset.data.cutout?.bbox;
      const info: ProductPhotoInfo = {
        band: asset.data.quality?.band ?? null,
        cutoutUrl:
          asset.data.cutout?.status === "ready" ? (asset.data.links?.cutout ?? null) : null,
        cutoutBox:
          Array.isArray(box) && box.length === 4 && box[2] > 0 && box[3] > 0
            ? [box[0], box[1], box[2], box[3]]
            : null,
      };
      return [p.skuClusterId, info] as const;
    }),
  );
  return Object.fromEntries(reads.filter((r) => r !== null));
}

/**
 * Studio brief form (006 US1, T038, T040). `?fromRunId=` restores the brief of
 * a finished run as a new run (FR-007); `?styleRef=` pins a campaign style (011);
 * `?revisionOf=` prefills the brief of an approval request the seller asked to
 * revise and shows her feedback; the new run is linked as its revision (010 FR-014).
 */
export default async function StudioPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const rawFrom = typeof params.fromRunId === "string" ? params.fromRunId : null;
  const fromRunId = rawFrom && RUN_ID_PATTERN.test(rawFrom) ? rawFrom : null;
  const rawStyleRef = typeof params.styleRef === "string" ? params.styleRef : null;
  const styleRef = rawStyleRef && ASSET_ID_PATTERN.test(rawStyleRef) ? rawStyleRef : null;
  const rawRevision = typeof params.revisionOf === "string" ? params.revisionOf : null;
  const revisionOf = rawRevision && APPROVAL_ID_PATTERN.test(rawRevision) ? rawRevision : null;
  // Library "Make promo" (017): preselect that product on a fresh brief.
  const rawSku = typeof params.sku === "string" ? params.sku : null;
  const initialProductSku = rawSku && LIBRARY_SKU_ID_PATTERN.test(rawSku) ? rawSku : null;
  const t = await getTranslations("studio");
  const tPlanner = await getTranslations("planner.entry");
  const tAll = await getTranslations();

  const [options, catalog, skus, ctx, source, styleRefs, prefill, calendar] =
    await Promise.all([
    getCampaignOptions(),
    getEngineCatalog(),
    listSkuClusters(),
    getTenantContext(),
    fromRunId && !revisionOf ? getCampaignRun(fromRunId) : Promise.resolve(null),
    resolveStyleRefs(styleRef),
    revisionOf ? getRevisionPrefill(revisionOf) : Promise.resolve(null),
    getPlannerCalendar(null, 3),
  ]);

  const thumbs: Record<string, string | null> = {};
  const photos: Record<string, ProductPhotoInfo> =
    options.ok && options.data.brandReady ? await coverPhotos(options.data.products) : {};
  if (skus.ok) {
    for (const sku of skus.data) {
      thumbs[sku.id] = sku.coverThumb ?? null;
      photos[sku.id] = { ...photos[sku.id], count: sku.memberCount };
    }
  }
  const upcomingOccasions = upcomingOccasionsOf(calendar.ok ? calendar.data : null);
  const canStart = ctx.ok ? ctx.data.permissions.includes("runs.start") : false;

  // Phones: compact title with Planner and Replays in a no-JS overflow menu
  // (017 B4); from md they are outline buttons beside the title.
  const menuItem =
    "flex min-h-11 items-center gap-2 rounded-md px-3 text-body text-neutral-fg1 outline-hidden focus-ring hover:bg-subtle-hover active:bg-subtle-pressed";
  const header = (
    <div className="relative [&+*]:mt-4 md:[&+*]:mt-6">
      <details className="group absolute top-0 right-0 z-10 md:hidden">
        <summary
          aria-label={t("moreActions")}
          className="flex size-11 cursor-pointer list-none items-center justify-center rounded-md text-neutral-fg2 outline-hidden focus-ring hover:bg-subtle-hover group-open:bg-subtle-pressed [&::-webkit-details-marker]:hidden"
        >
          <MoreHorizontal aria-hidden strokeWidth={ICON_STROKE} className="size-5" />
        </summary>
        <div className="absolute top-12 right-0 flex w-56 flex-col rounded-md border border-border-strong bg-card p-1">
          <Link href={PLANNER_HREF} className={menuItem}>
            <CalendarRange aria-hidden strokeWidth={ICON_STROKE} className="size-5 text-neutral-fg2" />
            {tPlanner("title")}
          </Link>
          <Link href={STUDIO_REPLAYS_HREF} className={menuItem}>
            <History aria-hidden strokeWidth={ICON_STROKE} className="size-5 text-neutral-fg2" />
            {t("replaysLink")}
          </Link>
        </div>
      </details>
      <PageHeader
        compact
        className="pt-1 pr-14 md:pt-4 md:pr-0"
        title={t("title")}
        description={t("description")}
        actions={
          <div className="hidden items-center gap-2 md:flex">
            <Link
              href={PLANNER_HREF}
              className={buttonVariants({ variant: "outline", className: "min-h-11" })}
            >
              <CalendarRange aria-hidden />
              {tPlanner("title")}
            </Link>
            <Link
              href={STUDIO_REPLAYS_HREF}
              className={buttonVariants({ variant: "outline", className: "min-h-11" })}
            >
              <History aria-hidden />
              {t("replaysLink")}
            </Link>
          </div>
        }
      />
    </div>
  );

  if (!options.ok) {
    return (
      <PageContainer>
        {header}
        <ErrorState
          title={t("loadError")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      </PageContainer>
    );
  }

  if (!options.data.brandReady) {
    return (
      <PageContainer>
        {header}
        <EmptyState
          icon={Palette}
          title={t("brandNotReady.title")}
          description={t("brandNotReady.body")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
          action={
            <Link href="/app/brand" className={buttonVariants({ className: "min-h-11" })}>
              {t("brandNotReady.action")}
            </Link>
          }
        />
      </PageContainer>
    );
  }

  if (options.data.products.length === 0) {
    return (
      <PageContainer>
        {header}
        <EmptyState
          icon={ImageIcon}
          title={t("noProducts.title")}
          description={t("noProducts.body")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
          action={
            <Link href="/app/library" className={buttonVariants({ className: "min-h-11" })}>
              {t("noProducts.action")}
            </Link>
          }
        />
      </PageContainer>
    );
  }

  const revision = prefill && prefill.ok ? prefill.data : null;
  const restored = revision ? revision.brief : source && source.ok ? source.data.brief : null;
  const feedbackChips = (revision?.feedback.chips ?? []).map((chip) => {
    const key = revisionChipLabelKey(chip);
    return key ? tAll(key) : chip;
  });
  const feedbackNote = revision?.feedback.note?.trim() ?? "";

  return (
    <PageContainer className="pb-24 md:pb-6">
      {header}
      {revisionOf ? (
        <MessageBar intent={revision ? "info" : "warning"} className="mb-4" data-testid="revision-banner">
          {revision ? (
            <>
              <span className="block font-semibold">{tAll("approval.revise.prefillBanner")}</span>
              {feedbackChips.length > 0 ? (
                <span className="block">
                  {tAll("approval.revise.feedbackLine", { chips: feedbackChips.join(", ") })}
                </span>
              ) : null}
              {feedbackNote ? <span className="block">{feedbackNote}</span> : null}
            </>
          ) : (
            tAll("approval.revise.prefillMissing")
          )}
        </MessageBar>
      ) : fromRunId ? (
        <MessageBar intent={restored ? "info" : "warning"} className="mb-4">
          {restored ? t("restore.banner") : t("restore.notFound")}
        </MessageBar>
      ) : null}
      <BriefFormUmkm
        options={options.data}
        catalog={catalog.ok ? catalog.data : null}
        thumbs={thumbs}
        photos={photos}
        upcomingOccasions={upcomingOccasions}
        initialBrief={restored}
        fromRunId={restored && !revision ? fromRunId : null}
        revisionOf={revision ? revisionOf : null}
        canStart={canStart}
        styleRefs={styleRefs}
        initialProductSku={initialProductSku}
      />
    </PageContainer>
  );
}
