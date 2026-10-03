import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { KitReview } from "@/components/brand/kit-review";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { MessageBar } from "@/components/ui/message-bar";
import { getBrand } from "@/lib/actions/brand/brand.actions";
import { getKitDraft } from "@/lib/actions/brand/draft.actions";
import { RUN_ID_PATTERN } from "@/lib/actions/runs/runs.types";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("brand.review");
  return { title: t("title") };
}

/**
 * Live draft screen (T037, T042): `?run=r-...` follows a kit run (for example
 * the auto start after the first library ingest); otherwise the tenant's
 * active kit run, if any.
 */
export default async function BrandReviewPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const params = await searchParams;
  const rawRun = Array.isArray(params.run) ? params.run[0] : params.run;
  const t = await getTranslations("brand");
  const [status, draft] = await Promise.all([getBrand(), getKitDraft()]);

  const runId =
    rawRun && RUN_ID_PATTERN.test(rawRun)
      ? rawRun
      : status.ok
        ? status.data.activeKitRunId
        : null;

  return (
    <PageContainer size="lg" className="pb-24 md:pb-6">
      <div className="pt-3">
        <Link
          href="/app/brand"
          className="-ml-2 inline-flex min-h-11 items-center gap-1.5 rounded-md px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover"
        >
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
          {t("back")}
        </Link>
      </div>
      <PageHeader
        className="pt-1 md:pt-1"
        title={t("review.title")}
        description={t("review.description")}
      />
      {!draft.ok ? (
        <MessageBar intent="error">{t("review.loadError")}</MessageBar>
      ) : (
        <KitReview initialDraft={draft.data} runId={runId} />
      )}
    </PageContainer>
  );
}
