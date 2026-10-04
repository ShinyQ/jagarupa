import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowRight, Ban, CheckCircle2, ShieldAlert, ShieldCheck, ShieldX, XCircle } from "lucide-react";

import { PageContainer } from "@/components/layout/page-container";
import { PageGrid, PageGridAside, PageGridMain } from "@/components/layout/page-grid";
import { PageHeader } from "@/components/layout/page-header";
import { RunIdChip } from "@/components/runs/run-id-chip";
import { channelPlatforms, isCampaignKind, runKindKey, systemDoneKey } from "@/components/runs/run-kind-label";
import { RunStatusBadge } from "@/components/runs/run-status-badge";
import { RunThumb } from "@/components/runs/run-thumb";
import { RunTimeline } from "@/components/runs/run-timeline";
import { buttonVariants } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { getRun } from "@/lib/actions/runs/runs.actions";
import type { Run, RunState } from "@/lib/actions/runs/runs.types";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { formatDateTime } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { studioRunHref } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";

export async function generateMetadata() {
  const t = await getTranslations("runs.detail");
  return { title: t("title") };
}

type VerdictState = Exclude<RunState, "queued" | "running">;
type PromoVerdict = NonNullable<Run["verdictStatus"]>;

/** Verdict block per finished state: teal done, crimson failed or blocked, sand cancelled. */
const VERDICT: Record<VerdictState, { icon: typeof CheckCircle2; className: string }> = {
  succeeded: { icon: CheckCircle2, className: "bg-teal-500 text-white" },
  blocked: { icon: ShieldAlert, className: "bg-crimson text-white" },
  failed: { icon: XCircle, className: "bg-crimson text-white" },
  cancelled: { icon: Ban, className: "bg-neutral-bg3 text-neutral-fg1" },
};

/** Promo verdicts: passed and approved teal, review amber, blocked crimson (Studio result blocks). */
const PROMO_VERDICT: Record<PromoVerdict, { icon: typeof CheckCircle2; className: string }> = {
  passed: { icon: ShieldCheck, className: "bg-teal-500 text-white" },
  review: { icon: ShieldAlert, className: "bg-warning text-warning-foreground" },
  blocked: { icon: ShieldX, className: "bg-crimson text-white" },
  approved: { icon: CheckCircle2, className: "bg-teal-500 text-white" },
};

export default async function RunDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const t = await getTranslations("runs.detail");
  const tRuns = await getTranslations("runs");
  const tRoot = await getTranslations();
  const rawLocale = await getLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const [ctx, run] = await Promise.all([getTenantContext(), getRun(id)]);
  const back = { href: "/app/runs", label: t("back") };

  if (!run.ok) {
    return (
      <PageContainer>
        <PageHeader back={back} title={t("title")} />
        <ErrorState
          title={run.error.code === "NOT_FOUND" ? t("notFound") : t("loadError")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      </PageContainer>
    );
  }

  const data = run.data;
  const kind = tRuns(`kind.${runKindKey(data.kind)}`);
  const isCampaign = isCampaignKind(data.kind);
  const done = systemDoneKey(data.kind);
  const title = isCampaign
    ? data.title || kind
    : done && data.state === "succeeded"
      ? tRuns(`done.${done}`)
      : kind;

  const promoVerdict = isCampaign && data.verdictStatus ? PROMO_VERDICT[data.verdictStatus] : null;
  const stateVerdict = data.state in VERDICT ? VERDICT[data.state as VerdictState] : null;
  const verdict = promoVerdict ?? stateVerdict;
  const verdictTitle = promoVerdict
    ? t(`verdictPromo.${data.verdictStatus as PromoVerdict}.title`)
    : t(`verdict.${data.state as VerdictState}.title`);
  const verdictBody = promoVerdict
    ? t(`verdictPromo.${data.verdictStatus as PromoVerdict}.body`)
    : t(`verdict.${data.state as VerdictState}.body`);
  const VerdictIcon = verdict?.icon;

  const occasionKey = `studio.occasions.${data.occasion}`;
  const occasion =
    data.occasion && data.occasion !== "none" && tRoot.has(occasionKey) ? tRoot(occasionKey) : null;
  const platforms = channelPlatforms(data.channels);
  const credits = data.credits?.actual ?? data.credits?.reserved ?? data.credits?.estimated ?? null;

  const facts: Array<{ label: string; value: string }> = [
    ...(occasion ? [{ label: t("facts.occasion"), value: occasion }] : []),
    ...(platforms.length > 0 ? [{ label: t("facts.channels"), value: platforms.join(", ") }] : []),
    ...(credits !== null ? [{ label: t("facts.credits"), value: String(credits) }] : []),
    { label: t("facts.started"), value: formatDateTime(data.createdAt, locale) },
  ];

  return (
    <PageContainer>
      <PageHeader
        back={back}
        eyebrow={t("title")}
        title={title}
        description={data.kind === "campaign_replay" && data.title ? kind : undefined}
      />
      <PageGrid variant="8-4">
        <PageGridMain>
          <RunTimeline
            run={data}
            canCancel={ctx.ok ? ctx.data.permissions.includes("runs.cancel") : false}
          />
        </PageGridMain>
        <PageGridAside sticky className="order-first lg:order-none">
          <section
            aria-label={t("summary")}
            className="overflow-hidden rounded-lg border border-neutral-stroke2 bg-card"
          >
            <div className="flex gap-4 p-3 lg:flex-col lg:gap-0 lg:p-0">
              <div className="shrink-0 lg:flex lg:justify-center lg:border-b lg:border-neutral-stroke2 lg:bg-neutral-bg2 lg:p-4">
                <RunThumb kind={data.kind} src={data.heroThumbUrl} eager className="w-24 lg:w-52" />
              </div>
              <div className="flex min-w-0 flex-1 flex-col gap-3 lg:p-4">
                {!verdict ? <RunStatusBadge state={data.state} /> : null}
                <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1.5 text-caption">
                  {facts.map((fact) => (
                    <div key={fact.label} className="contents">
                      <dt className="text-neutral-fg3">{fact.label}</dt>
                      <dd className="min-w-0 text-neutral-fg1 metric">{fact.value}</dd>
                    </div>
                  ))}
                </dl>
              </div>
            </div>
            <div className="flex flex-col gap-3 p-3 pt-0 lg:p-4 lg:pt-0">
              {verdict && VerdictIcon ? (
                <div className={cn("flex items-start gap-3 rounded-md p-3", verdict.className)}>
                  <VerdictIcon aria-hidden strokeWidth={ICON_STROKE} className="mt-0.5 size-6 shrink-0" />
                  <div className="flex min-w-0 flex-col gap-0.5">
                    <p className="text-subtitle font-semibold">{verdictTitle}</p>
                    <p className="text-caption opacity-90">{verdictBody}</p>
                  </div>
                </div>
              ) : null}
              {isCampaign ? (
                <Link href={studioRunHref(data.runId)} className={buttonVariants({ size: "lg", className: "w-full" })}>
                  {t("openStudio")}
                  <ArrowRight aria-hidden />
                </Link>
              ) : null}
              <RunIdChip runId={data.runId} />
            </div>
          </section>
        </PageGridAside>
      </PageGrid>
    </PageContainer>
  );
}
