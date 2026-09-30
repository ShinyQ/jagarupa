import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { History, ImageIcon, Palette } from "lucide-react";

import { type BriefStyleRefs, BriefFormUmkm } from "@/components/campaign/brief-form-umkm";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { MessageBar } from "@/components/ui/message-bar";
import { getRevisionPrefill } from "@/lib/actions/approval/approval.actions";
import { getBrand } from "@/lib/actions/brand/brand.actions";
import { getCampaignRun } from "@/lib/actions/campaign/detail.actions";
import { previewStyleMemory } from "@/lib/actions/campaign-library/style-memory.actions";
import { getCampaignOptions } from "@/lib/actions/campaign/options.actions";
import { getEngineCatalog } from "@/lib/actions/images/catalog.actions";
import { listSkuClusters } from "@/lib/actions/library/skus.actions";
import { RUN_ID_PATTERN } from "@/lib/actions/runs/runs.types";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { getCurrentVoiceBrief, getVoiceOptions } from "@/lib/actions/voice/voice.actions";
import { PLANNER_HREF, STUDIO_REPLAYS_HREF } from "@/lib/nav/seller-menu";
import { revisionChipLabelKey } from "@/lib/approval/revision-chips";
import { APPROVAL_ID_PATTERN } from "@/lib/types/approval";
import { ASSET_ID_PATTERN } from "@/lib/types/campaign";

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
  const t = await getTranslations("studio");
  const tPlanner = await getTranslations("planner.entry");
  const tAll = await getTranslations();

  const [options, catalog, skus, ctx, source, styleRefs, voiceOptions, voiceDraft, prefill] =
    await Promise.all([
    getCampaignOptions(),
    getEngineCatalog(),
    listSkuClusters(),
    getTenantContext(),
    fromRunId && !revisionOf ? getCampaignRun(fromRunId) : Promise.resolve(null),
    resolveStyleRefs(styleRef),
    getVoiceOptions(),
    fromRunId ? Promise.resolve(null) : getCurrentVoiceBrief(),
    revisionOf ? getRevisionPrefill(revisionOf) : Promise.resolve(null),
  ]);

  const thumbs: Record<string, string | null> = {};
  if (skus.ok) {
    for (const sku of skus.data) thumbs[sku.id] = sku.coverThumb ?? null;
  }
  const canStart = ctx.ok ? ctx.data.permissions.includes("runs.start") : false;

  const header = (
    <PageHeader
      className="pt-3 md:pt-4"
      title={t("title")}
      description={t("description")}
      actions={
        <>
          <Link
            href={PLANNER_HREF}
            className={buttonVariants({ variant: "outline", className: "min-h-11" })}
          >
            {tPlanner("title")}
          </Link>
          <Link
            href={STUDIO_REPLAYS_HREF}
            className={buttonVariants({ variant: "outline", className: "min-h-11" })}
          >
            <History aria-hidden />
            {t("replaysLink")}
          </Link>
        </>
      }
    />
  );

  if (!options.ok) {
    return (
      <PageContainer size="md">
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
      <PageContainer size="md">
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
      <PageContainer size="md">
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
    <PageContainer size="md" className="pb-24 md:pb-6">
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
        initialBrief={restored}
        fromRunId={restored && !revision ? fromRunId : null}
        revisionOf={revision ? revisionOf : null}
        canStart={canStart}
        styleRefs={styleRefs}
        voiceOptions={voiceOptions.ok ? voiceOptions.data : null}
        voiceDraft={voiceDraft && voiceDraft.ok ? voiceDraft.data : null}
      />
    </PageContainer>
  );
}
