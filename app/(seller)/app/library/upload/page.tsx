import { getTranslations } from "next-intl/server";

import { PageContainer } from "@/components/layout/page-container";
import {
  PageGrid,
  PageGridAside,
  PageGridMain,
} from "@/components/layout/page-grid";
import { PageHeader } from "@/components/layout/page-header";
import { CrossBorderNotice } from "@/components/library/cross-border-notice";
import {
  type ExamplePhoto,
  PhotoExamples,
} from "@/components/library/photo-examples";
import { QuotaMeter } from "@/components/library/quota-meter";
import {
  type RetakeSource,
  UploadPanel,
} from "@/components/library/upload-panel";
import { MessageBar } from "@/components/ui/message-bar";
import {
  getLibraryAsset,
  listLibraryAssets,
} from "@/lib/actions/library/assets.actions";
import {
  isLibraryCategory,
  LIBRARY_ASSET_ID_PATTERN,
  type LibraryAssetSummary,
} from "@/lib/actions/library/library.types";
import { getLibraryLimits } from "@/lib/actions/library/limits.actions";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { safeReturnTo } from "@/lib/nav/return-to";

export async function generateMetadata() {
  const t = await getTranslations("library.upload");
  return { title: t("title") };
}

const BAND_RANK: Record<string, number> = { good: 0, fair: 1 };

/** Up to 3 of the seller's own product photos that make good examples. */
function pickExamples(
  items: LibraryAssetSummary[],
  altFor: (name: string) => string,
): ExamplePhoto[] {
  return items
    .filter(
      (item) =>
        !!item.thumb &&
        item.status === "ready" &&
        item.qualityBand !== null &&
        item.qualityBand !== undefined &&
        item.qualityBand in BAND_RANK,
    )
    .sort(
      (a, b) =>
        BAND_RANK[a.qualityBand ?? "fair"] - BAND_RANK[b.qualityBand ?? "fair"],
    )
    .slice(0, 3)
    .map((item) => ({
      id: item.id,
      src: item.thumb as string,
      alt: altFor(item.productName?.trim() || ""),
    }));
}

/**
 * Upload screen (FR-001 to FR-004, FR-044, US1). `?retakeOf=la-...` opens the
 * retake flow with exactly one photo (FR-036).
 */
export default async function LibraryUploadPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const rawRetake = Array.isArray(params.retakeOf)
    ? params.retakeOf[0]
    : params.retakeOf;
  const retakeId =
    rawRetake && LIBRARY_ASSET_ID_PATTERN.test(rawRetake) ? rawRetake : null;
  // Opened from the Studio brief: come back there when done (017 T032).
  const returnTo = retakeId ? null : safeReturnTo(params.returnTo);

  const t = await getTranslations("library");
  const [ctx, limits, old, samples] = await Promise.all([
    getTenantContext(),
    getLibraryLimits(),
    retakeId ? getLibraryAsset(retakeId) : Promise.resolve(null),
    listLibraryAssets({ category: ["product", "packaging"], limit: 12 }),
  ]);
  if (!ctx.ok) return null;
  const canUpload =
    ctx.data.permissions.includes("library.write") ||
    ctx.data.roles.includes("owner");

  let retake: RetakeSource | null = null;
  if (old?.ok) {
    const category = isLibraryCategory(old.data.category)
      ? old.data.category
      : "other";
    retake = {
      id: old.data.id,
      thumb: old.data.links?.thumb ?? null,
      name:
        old.data.productName?.trim() ||
        old.data.lineage?.fileName ||
        t(`category.${category}`),
    };
  }

  const examples = samples.ok
    ? pickExamples(samples.data.items, (name) =>
        name
          ? t("upload.examples.photoAlt", { name })
          : t("upload.examples.photoAltPlain"),
      )
    : [];

  return (
    <PageContainer>
      <PageHeader
        back={{
          href: retake
            ? `/app/library/${retake.id}`
            : (returnTo ?? "/app/library"),
          label: retake
            ? t("detail.title")
            : returnTo
              ? t("upload.backToStudio")
              : t("upload.back"),
        }}
        compact
        title={retake ? t("upload.retakeTitle") : t("upload.title")}
        description={
          retake ? t("upload.retakeDescription") : t("upload.description")
        }
        meta={
          limits.ok ? (
            <QuotaMeter limits={limits.data} mobile="none" />
          ) : undefined
        }
      />
      <PageGrid variant="7-5">
        <PageGridMain className="gap-4">
          {!canUpload ? (
            <MessageBar intent="info">{t("detail.readOnly")}</MessageBar>
          ) : null}
          {retakeId && !retake ? (
            <MessageBar intent="warning">{t("detail.notFound")}</MessageBar>
          ) : null}
          {retakeId && !retake ? null : (
            <UploadPanel
              retake={retake}
              returnTo={returnTo}
              demo={ctx.data.demo}
              canUpload={canUpload}
              noticeClassName="lg:hidden"
            />
          )}
        </PageGridMain>
        <PageGridAside sticky>
          <PhotoExamples photos={examples} />
          <CrossBorderNotice className="hidden lg:block" />
        </PageGridAside>
      </PageGrid>
    </PageContainer>
  );
}
