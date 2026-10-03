import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft, ArrowRight, Ban, CheckCircle2, ShieldAlert, XCircle } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { runKindKey } from "@/components/runs/run-kind-label";
import { RunTimeline } from "@/components/runs/run-timeline";
import { buttonVariants } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { getRun } from "@/lib/actions/runs/runs.actions";
import type { RunState } from "@/lib/actions/runs/runs.types";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { studioRunHref } from "@/lib/nav/seller-menu";
import { CAMPAIGN_RUN_KINDS } from "@/lib/types/campaign";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export async function generateMetadata() {
  const t = await getTranslations("runs.detail");
  return { title: t("title") };
}

type VerdictState = Exclude<RunState, "queued" | "running">;

/** Verdict block per finished state: teal done, crimson failed or blocked, sand cancelled. */
const VERDICT: Record<VerdictState, { icon: typeof CheckCircle2; className: string }> = {
  succeeded: { icon: CheckCircle2, className: "bg-teal-500 text-white" },
  blocked: { icon: ShieldAlert, className: "bg-crimson text-white" },
  failed: { icon: XCircle, className: "bg-crimson text-white" },
  cancelled: { icon: Ban, className: "bg-neutral-bg3 text-neutral-fg1" },
};

export default async function RunDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const t = await getTranslations("runs.detail");
  const tRuns = await getTranslations("runs");
  const rawLocale = await getLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const [ctx, run] = await Promise.all([getTenantContext(), getRun(id)]);

  const back = (
    <Link
      href="/app/runs"
      className="-ml-2 inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
    >
      <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
      {t("back")}
    </Link>
  );

  if (!run.ok) {
    return (
      <PageContainer size="md">
        {back}
        <PageHeader title={t("title")} className="pt-1" />
        <ErrorState
          title={run.error.code === "NOT_FOUND" ? t("notFound") : t("loadError")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      </PageContainer>
    );
  }

  const data = run.data;
  const kind = tRuns(`kind.${runKindKey(data.kind)}`);
  const isCampaign = (CAMPAIGN_RUN_KINDS as readonly string[]).includes(data.kind);
  const verdict = data.state in VERDICT ? VERDICT[data.state as VerdictState] : null;
  const VerdictIcon = verdict?.icon;

  return (
    <PageContainer size="md">
      {back}
      <PageHeader
        title={t("title")}
        description={`${kind} \u00b7 ${tRuns("startedAt", { time: formatDateTime(data.createdAt, locale) })}`}
        className="pt-1"
      />
      <div className="flex flex-col gap-4">
        {verdict && VerdictIcon ? (
          <section
            aria-label={t(`verdict.${data.state as VerdictState}.title`)}
            className={cn("flex items-start gap-3 rounded-lg p-4 md:p-5", verdict.className)}
          >
            <VerdictIcon aria-hidden strokeWidth={ICON_STROKE} className="mt-0.5 size-7 shrink-0" />
            <div className="flex min-w-0 flex-col gap-1">
              <p className="text-title3">{t(`verdict.${data.state as VerdictState}.title`)}</p>
              <p className="text-body opacity-90">{t(`verdict.${data.state as VerdictState}.body`)}</p>
            </div>
          </section>
        ) : null}
        {isCampaign ? (
          <Link
            href={studioRunHref(data.runId)}
            className={buttonVariants({ size: "lg", className: "w-full sm:w-auto sm:self-start" })}
          >
            {t("openStudio")}
            <ArrowRight aria-hidden />
          </Link>
        ) : null}
        <RunTimeline
          run={data}
          canCancel={ctx.ok ? ctx.data.permissions.includes("runs.cancel") : false}
        />
      </div>
    </PageContainer>
  );
}
