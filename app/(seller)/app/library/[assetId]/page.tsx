import type { ReactNode } from "react";

import Link from "next/link";

import { ChevronLeft, Megaphone } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import {
  AssetDeleteButton,
  ReingestButton,
  SafetyConfirmButton,
} from "@/components/library/asset-admin-actions";
import { AssetEditSheet } from "@/components/library/asset-edit-sheet";
import { AssetThumb, Checkerboard } from "@/components/library/asset-thumb";
import { ConsentCard } from "@/components/library/consent-card";
import { CutoutPreview } from "@/components/library/cutout-preview";
import { DuplicateGroup } from "@/components/library/duplicate-group";
import {
  QualityBadge,
  QualitySubScores,
} from "@/components/library/quality-badge";
import { RetakeTips } from "@/components/library/retake-tips";
import { SimilarStrip } from "@/components/library/similar-strip";
import { Badge } from "@/components/ui/badge";
import { buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { MessageBar } from "@/components/ui/message-bar";
import { Tag } from "@/components/ui/tag";
import { getLibraryAsset } from "@/lib/actions/library/assets.actions";
import {
  isLibraryCategory,
  type LibraryAssetView,
} from "@/lib/actions/library/library.types";
import { listSkuClusters } from "@/lib/actions/library/skus.actions";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { STUDIO_HREF, studioProductHref } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";

export async function generateMetadata() {
  const t = await getTranslations("library.detail");
  return { title: t("title") };
}

const PRODUCT_CATEGORIES = new Set(["product", "packaging"]);
const STAFF_CATEGORIES = new Set(["staff", "owner"]);

function Section({
  id,
  title,
  children,
}: {
  id: string;
  title: ReactNode;
  children: ReactNode;
}) {
  return (
    <Card className="p-4 md:p-5">
      <section aria-labelledby={id} className="flex flex-col gap-3">
        <h2 id={id} className="text-title3 text-neutral-fg1">
          {title}
        </h2>
        {children}
      </section>
    </Card>
  );
}

/** Asset detail (FR-033): image, cutout, description, scores, tips, product, people, history. */
export default async function LibraryAssetPage({
  params,
}: {
  params: Promise<{ assetId: string }>;
}) {
  const { assetId } = await params;
  const t = await getTranslations("library");
  const rawLocale = await getLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const [ctx, result, skus] = await Promise.all([
    getTenantContext(),
    getLibraryAsset(assetId),
    listSkuClusters(),
  ]);

  const back = (
    <Link
      href="/app/library"
      className="-ml-1.5 inline-flex min-h-11 w-fit items-center gap-1 rounded-md pr-2 pl-0.5 text-body font-semibold text-neutral-fg2 outline-hidden focus-ring transition-colors duration-150 ease-jr hover:text-neutral-fg1 motion-reduce:transition-none md:min-h-9"
    >
      <ChevronLeft aria-hidden strokeWidth={ICON_STROKE} className="size-5" />
      {t("detail.back")}
    </Link>
  );

  if (!result.ok || !ctx.ok) {
    return (
      <PageContainer>
        {back}
        <ErrorState
          title={
            !result.ok && result.error.code === "NOT_FOUND"
              ? t("detail.notFound")
              : t("detail.loadError")
          }
          description={t("errorHint")}
          className="mt-4 rounded-lg border border-neutral-stroke2 bg-card"
        />
      </PageContainer>
    );
  }

  const asset: LibraryAssetView = result.data;
  const demo = ctx.data.demo;
  const canEdit =
    asset.canEdit &&
    (ctx.data.permissions.includes("library.write") ||
      ctx.data.roles.includes("owner"));
  const products = skus.ok
    ? skus.data.map((sku) => ({ id: sku.id, name: sku.name }))
    : [];
  const category = isLibraryCategory(asset.category) ? asset.category : "other";
  const categoryLabel = t(`category.${category}`);
  const name = asset.productName?.trim() || categoryLabel;
  const description = asset.description ?? null;
  const caption =
    (locale === "id" ? description?.captionId : description?.captionEn) ||
    description?.captionId ||
    "";
  const otherCaption =
    locale === "id" ? description?.captionEn : description?.captionId;
  const quarantined =
    asset.status === "quarantined" || asset.safety?.status === "quarantined";
  const processing =
    asset.status === "uploaded" || asset.status === "processing";
  const failed = asset.status === "failed";
  const safetyReview = asset.safety?.status === "needs_review";
  const quality = asset.quality ?? null;
  const sku = asset.skuClusterId
    ? ((skus.ok ? skus.data.find((s) => s.id === asset.skuClusterId) : null) ??
      null)
    : null;
  const edited = new Set<string>(asset.userEdited ?? []);
  const imageSrc = asset.links?.working ?? asset.links?.thumb ?? null;
  const needsCutoutRun =
    canEdit &&
    asset.status === "ready" &&
    PRODUCT_CATEGORIES.has(category) &&
    asset.cutout?.status === "none";
  const canPromo =
    !quarantined && !processing && !failed && asset.status !== "deleted";
  const similarAvailable =
    !quarantined && !processing && !failed && asset.status !== "deleted";

  const editedMark = (field: string) =>
    edited.has(field) ? (
      <Badge appearance="outline" color="neutral" size="sm">
        {t("detail.userEdited")}
      </Badge>
    ) : null;

  return (
    <PageContainer>
      {back}
      <div className="mt-2 grid items-start gap-4 lg:mt-3 lg:grid-cols-12 lg:gap-8">
        <div className="-mx-4 flex flex-col gap-3 sm:mx-0 lg:sticky lg:top-6 lg:col-span-7">
          {imageSrc && !quarantined ? (
            <div className="relative overflow-hidden bg-neutral-bg3 sm:rounded-lg">
              {category === "logo" ? <Checkerboard /> : null}
              <img
                src={imageSrc}
                alt={caption || t("detail.imageAlt", { name })}
                decoding="async"
                referrerPolicy="no-referrer"
                className="relative mx-auto max-h-[62dvh] w-full object-contain lg:max-h-[calc(100dvh-7rem)]"
              />
            </div>
          ) : (
            <AssetThumb
              src={null}
              alt=""
              hidden={quarantined}
              hiddenLabel={t("hiddenThumb")}
              missingLabel={t("noThumb")}
              className="sm:rounded-lg"
            />
          )}
        </div>

        <div className="flex min-w-0 flex-col gap-4 lg:col-span-5">
          <Card className="flex flex-col gap-4 p-4 md:p-5">
            <div>
              <PageHeader
                size="sm"
                divider={false}
                className="[&_h1]:text-title2 max-sm:[&>div]:flex-row max-sm:[&>div]:items-start"
                title={name}
                description={asset.variant ? asset.variant : undefined}
                meta={
                  <>
                    <Badge appearance="tint" color="neutral">
                      {categoryLabel}
                    </Badge>
                    {editedMark("category")}
                    {quality ? <QualityBadge band={quality.band} /> : null}
                    {asset.status !== "ready" ? (
                      <Badge
                        appearance="tint"
                        color={
                          failed || quarantined
                            ? "danger"
                            : asset.status === "needs_review"
                              ? "warning"
                              : "informative"
                        }
                      >
                        {t.has(`status.${asset.status}`)
                          ? t(`status.${asset.status}`)
                          : asset.status}
                      </Badge>
                    ) : null}
                  </>
                }
                actions={
                  canEdit && !quarantined ? (
                    <AssetEditSheet asset={asset} products={products} />
                  ) : undefined
                }
              />
            </div>

            {description?.tags?.length ? (
              <div className="flex flex-wrap items-center gap-1.5">
                <ul
                  aria-label={t("detail.tags")}
                  className="flex flex-wrap gap-1.5"
                >
                  {description.tags.map((tag) => (
                    <li key={tag}>
                      <Tag variant="neutral">{tag}</Tag>
                    </li>
                  ))}
                </ul>
                {editedMark("tags")}
              </div>
            ) : null}

            {canPromo ? (
              <Link
                href={asset.skuClusterId ? studioProductHref(asset.skuClusterId) : STUDIO_HREF}
                className={cn(
                  buttonVariants({ variant: "primary", size: "lg" }),
                  "w-full",
                )}
              >
                <Megaphone aria-hidden />
                {t("detail.usePromo")}
              </Link>
            ) : null}

            {quarantined ? (
              <MessageBar
                intent="error"
                layout="multiline"
                title={t("detail.quarantinedTitle")}
              >
                {t("detail.quarantinedBody")}
              </MessageBar>
            ) : null}
            {safetyReview && !quarantined ? (
              <MessageBar
                intent="warning"
                layout="multiline"
                title={t("detail.safetyTitle")}
              >
                {t("detail.safetyBody")}
              </MessageBar>
            ) : null}
            {safetyReview && !quarantined && canEdit ? (
              <SafetyConfirmButton assetId={asset.id} etag={asset.etag} />
            ) : null}
            {processing ? (
              <MessageBar intent="info">
                {t("detail.processingBody")}
              </MessageBar>
            ) : null}
            {failed ? (
              <MessageBar intent="error" layout="multiline">
                {t("detail.reprocessHint")}
                {asset.failure?.step ? (
                  <span className="block">
                    {t("detail.failure", { step: asset.failure.step })}
                  </span>
                ) : null}
              </MessageBar>
            ) : null}
            {failed && canEdit ? <ReingestButton assetId={asset.id} /> : null}
            {needsCutoutRun ? (
              <>
                <MessageBar intent="info">
                  {t("detail.recategorizeHint")}
                </MessageBar>
                <ReingestButton assetId={asset.id} />
              </>
            ) : null}
          </Card>

          {PRODUCT_CATEGORIES.has(category) ||
          asset.cutout?.status !== "none" ? (
            <Section id="cutout" title={t("cutout.title")}>
              <CutoutPreview
                cutout={asset.cutout}
                src={asset.links?.cutout ?? null}
                name={name}
              />
            </Section>
          ) : null}

          {quality ? (
            <Section id="quality" title={t("detail.quality")}>
              <QualitySubScores quality={quality} />
              {quality.band !== "good" || quality.retakeTipIds.length > 0 ? (
                <>
                  <h3 className="text-subtitle text-neutral-fg1">
                    {t("detail.tips")}
                  </h3>
                  <RetakeTips
                    assetId={asset.id}
                    tipIds={quality.retakeTipIds}
                    canRetake={canEdit}
                  />
                </>
              ) : null}
            </Section>
          ) : null}

          {description ? (
            <Section id="description" title={t("detail.caption")}>
              {caption ? (
                <p className="text-body text-neutral-fg1">{caption}</p>
              ) : null}
              {otherCaption ? (
                <div>
                  <p className="text-caption text-neutral-fg3">
                    {t("detail.captionOther")}
                  </p>
                  <p className="text-body text-neutral-fg2">{otherCaption}</p>
                </div>
              ) : null}
              <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-body">
                {description.scene ? (
                  <>
                    <dt className="text-neutral-fg3">{t("detail.scene")}</dt>
                    <dd className="text-neutral-fg1">{description.scene}</dd>
                  </>
                ) : null}
                {description.props?.length ? (
                  <>
                    <dt className="text-neutral-fg3">{t("detail.props")}</dt>
                    <dd className="text-neutral-fg1">
                      {description.props.join(", ")}
                    </dd>
                  </>
                ) : null}
              </dl>
              <div>
                <h3 className="text-subtitle text-neutral-fg1">
                  {t("detail.textRead")}
                </h3>
                {description.ocrText ? (
                  <p className="mt-1 rounded-md bg-neutral-bg3 p-3 font-mono text-caption whitespace-pre-wrap text-neutral-fg1">
                    {description.ocrText}
                  </p>
                ) : (
                  <p className="mt-1 text-body text-neutral-fg2">
                    {t("detail.noText")}
                  </p>
                )}
              </div>
            </Section>
          ) : null}

          {asset.dominantColors?.length ? (
            <Section id="colors" title={t("detail.colors")}>
              <ul className="flex flex-wrap gap-3">
                {asset.dominantColors.map((color) => {
                  const percent = Math.round((color.ratio ?? 0) * 100);
                  return (
                    <li key={color.hex} className="flex items-center gap-2">
                      <span
                        aria-hidden
                        className="size-10 rounded-md border border-neutral-stroke2"
                        style={{ backgroundColor: color.hex }}
                      />
                      <span className="font-mono text-caption text-neutral-fg2">
                        {t("detail.colorSwatch", { hex: color.hex, percent })}
                      </span>
                    </li>
                  );
                })}
              </ul>
            </Section>
          ) : null}

          <Section id="product" title={t("detail.product")}>
            {sku ? (
              <div className="flex flex-wrap items-center gap-2">
                <Link
                  href={`/app/library/products/${sku.id}`}
                  className="inline-flex min-h-11 items-center rounded-md text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
                >
                  {sku.name}
                </Link>
                {editedMark("skuClusterId")}
              </div>
            ) : (
              <p className="text-body text-neutral-fg2">
                {t("detail.noProduct")}
              </p>
            )}
            <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-body">
              <dt className="text-neutral-fg3">
                {t("detail.fieldProductName")}
              </dt>
              <dd className="flex flex-wrap items-center gap-2 text-neutral-fg1">
                {asset.productName ?? "-"}
                {editedMark("productName")}
              </dd>
              <dt className="text-neutral-fg3">{t("detail.variant")}</dt>
              <dd className="flex flex-wrap items-center gap-2 text-neutral-fg1">
                {asset.variant ?? "-"}
                {editedMark("variant")}
              </dd>
            </dl>
          </Section>

          {asset.duplicate?.groupId ? (
            <Section id="duplicates" title={t("duplicates.title")}>
              <DuplicateGroup
                assetId={asset.id}
                duplicate={asset.duplicate}
                canEdit={canEdit}
              />
            </Section>
          ) : null}

          {asset.people.count > 0 ||
          STAFF_CATEGORIES.has(category) ||
          asset.people.consent !== "not_applicable" ? (
            <Section id="people" title={t("consent.title")}>
              <ConsentCard
                assetId={asset.id}
                etag={asset.etag}
                people={asset.people}
                staffCategory={STAFF_CATEGORIES.has(category)}
                canEdit={canEdit}
              />
            </Section>
          ) : null}

          <Section id="source" title={t("detail.source")}>
            <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1.5 text-body">
              <dt className="text-neutral-fg3">{t("detail.fileName")}</dt>
              <dd className="truncate text-neutral-fg1">
                {asset.lineage.fileName}
              </dd>
              <dt className="text-neutral-fg3">{t("detail.source")}</dt>
              <dd className="text-neutral-fg1">
                {t.has(`detail.sourceType.${asset.lineage.source}`)
                  ? t(`detail.sourceType.${asset.lineage.source}`)
                  : asset.lineage.source}
              </dd>
              <dt className="text-neutral-fg3">{t("detail.uploadedAt")}</dt>
              <dd className="text-neutral-fg1">
                {formatDateTime(asset.lineage.uploadedAt, locale)}
              </dd>
              <dt className="text-neutral-fg3">{t("detail.uploadedBy")}</dt>
              <dd className="truncate text-neutral-fg1">
                {asset.lineage.uploadedBy}
              </dd>
              {asset.processedAt ? (
                <>
                  <dt className="text-neutral-fg3">
                    {t("detail.processedAt")}
                  </dt>
                  <dd className="text-neutral-fg1">
                    {formatDateTime(asset.processedAt, locale)}
                  </dd>
                </>
              ) : null}
              {asset.lineage.retakeOf ? (
                <>
                  <dt className="text-neutral-fg3">{t("detail.retakeOf")}</dt>
                  <dd>
                    <Link
                      href={`/app/library/${asset.lineage.retakeOf}`}
                      className="text-brand-foreground outline-hidden focus-ring hover:underline"
                    >
                      {t("detail.openOriginal")}
                    </Link>
                  </dd>
                </>
              ) : null}
            </dl>
            {asset.lineage.runIds?.length ? (
              <div>
                <h3 className="text-subtitle text-neutral-fg1">
                  {t("detail.history")}
                </h3>
                <ul className="mt-1 flex flex-wrap gap-2">
                  {asset.lineage.runIds.map((runId, index) => (
                    <li key={runId}>
                      <Link
                        href={`/app/runs/${runId}`}
                        className="inline-flex min-h-11 items-center rounded-md px-1 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
                      >
                        {t("detail.runLink", { index: index + 1 })}
                      </Link>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}
          </Section>
        </div>
      </div>

      <div className="mt-6 flex flex-col gap-4">
        <Section id="similar" title={t("similar.title")}>
          <SimilarStrip assetId={asset.id} available={similarAvailable} />
        </Section>
        {canEdit ? (
          <AssetDeleteButton assetId={asset.id} etag={asset.etag} demo={demo} />
        ) : null}
      </div>
    </PageContainer>
  );
}
