import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { History, ImageIcon, Palette } from "lucide-react";

import { BriefFormUmkm } from "@/components/campaign/brief-form-umkm";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { buttonVariants } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { ErrorState } from "@/components/ui/error-state";
import { MessageBar } from "@/components/ui/message-bar";
import { getCampaignRun } from "@/lib/actions/campaign/detail.actions";
import { getCampaignOptions } from "@/lib/actions/campaign/options.actions";
import { getEngineCatalog } from "@/lib/actions/images/catalog.actions";
import { listSkuClusters } from "@/lib/actions/library/skus.actions";
import { RUN_ID_PATTERN } from "@/lib/actions/runs/runs.types";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { STUDIO_REPLAYS_HREF } from "@/lib/nav/seller-menu";

export async function generateMetadata() {
  const t = await getTranslations("studio");
  return { title: t("title") };
}

/**
 * Studio brief form (006 US1, T038, T040). `?fromRunId=` restores the brief of
 * a finished run as a new run (FR-007).
 */
export default async function StudioPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const rawFrom = typeof params.fromRunId === "string" ? params.fromRunId : null;
  const fromRunId = rawFrom && RUN_ID_PATTERN.test(rawFrom) ? rawFrom : null;
  const t = await getTranslations("studio");

  const [options, catalog, skus, ctx, source] = await Promise.all([
    getCampaignOptions(),
    getEngineCatalog(),
    listSkuClusters(),
    getTenantContext(),
    fromRunId ? getCampaignRun(fromRunId) : Promise.resolve(null),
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
        <Link
          href={STUDIO_REPLAYS_HREF}
          className={buttonVariants({ variant: "outline", className: "min-h-11" })}
        >
          <History aria-hidden />
          {t("replaysLink")}
        </Link>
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

  const restored = source && source.ok ? source.data.brief : null;

  return (
    <PageContainer size="md" className="pb-24 md:pb-6">
      {header}
      {fromRunId ? (
        <MessageBar intent={restored ? "info" : "warning"} className="mb-4">
          {restored ? t("restore.banner") : t("restore.notFound")}
        </MessageBar>
      ) : null}
      <BriefFormUmkm
        options={options.data}
        catalog={catalog.ok ? catalog.data : null}
        thumbs={thumbs}
        initialBrief={restored}
        fromRunId={restored ? fromRunId : null}
        canStart={canStart}
      />
    </PageContainer>
  );
}
