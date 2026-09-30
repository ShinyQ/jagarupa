import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { RunTimeline } from "@/components/runs/run-timeline";
import { ErrorState } from "@/components/ui/error-state";
import { getRun } from "@/lib/actions/runs/runs.actions";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";

export async function generateMetadata() {
  const t = await getTranslations("runs.detail");
  return { title: t("title") };
}

export default async function RunDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const t = await getTranslations("runs.detail");
  const [ctx, run] = await Promise.all([getTenantContext(), getRun(id)]);

  const back = (
    <Link
      href="/app/runs"
      className="-ml-2 inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-body text-brand-foreground outline-hidden focus-ring hover:underline"
    >
      <ArrowLeft aria-hidden strokeWidth={1.5} className="size-4" />
      {t("back")}
    </Link>
  );

  return (
    <PageContainer size="md">
      <div className="pt-3">{back}</div>
      <PageHeader title={t("title")} className="pt-1 md:pt-1" />
      {run.ok ? (
        <RunTimeline
          run={run.data}
          canCancel={
            ctx.ok ? ctx.data.permissions.includes("runs.cancel") : false
          }
        />
      ) : (
        <ErrorState
          title={
            run.error.code === "NOT_FOUND" ? t("notFound") : t("loadError")
          }
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      )}
    </PageContainer>
  );
}
