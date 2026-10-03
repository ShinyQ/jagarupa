import Link from "next/link";

import { ArrowLeft } from "lucide-react";
import { getTranslations } from "next-intl/server";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import {
  type RetakeSource,
  UploadPanel,
} from "@/components/library/upload-panel";
import { MessageBar } from "@/components/ui/message-bar";
import { getLibraryAsset } from "@/lib/actions/library/assets.actions";
import {
  isLibraryCategory,
  LIBRARY_ASSET_ID_PATTERN,
} from "@/lib/actions/library/library.types";
import { getLibraryLimits } from "@/lib/actions/library/limits.actions";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { safeReturnTo } from "@/lib/nav/return-to";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("library.upload");
  return { title: t("title") };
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
  const [ctx, limits, old] = await Promise.all([
    getTenantContext(),
    getLibraryLimits(),
    retakeId ? getLibraryAsset(retakeId) : Promise.resolve(null),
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

  return (
    <PageContainer size="md">
      <div>
        <Link
          href={
            retake
              ? `/app/library/${retake.id}`
              : (returnTo ?? "/app/library")
          }
          className="-ml-2 inline-flex min-h-11 items-center gap-1.5 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
          {retake
            ? t("detail.title")
            : returnTo
              ? t("upload.backToStudio")
              : t("upload.back")}
        </Link>
      </div>
      <PageHeader
        className="pt-1 md:pt-1"
        title={retake ? t("upload.retakeTitle") : t("upload.title")}
        description={
          retake ? t("upload.retakeDescription") : t("upload.description")
        }
      />
      <div className="flex flex-col gap-4">
        {!canUpload ? (
          <MessageBar intent="info">{t("detail.readOnly")}</MessageBar>
        ) : null}
        {retakeId && !retake ? (
          <MessageBar intent="warning">{t("detail.notFound")}</MessageBar>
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
        {retakeId && !retake ? null : (
          <UploadPanel
            retake={retake}
            returnTo={returnTo}
            demo={ctx.data.demo}
            canUpload={canUpload}
          />
        )}
      </div>
    </PageContainer>
  );
}
