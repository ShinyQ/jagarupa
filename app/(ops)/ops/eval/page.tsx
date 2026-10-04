import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { Activity } from "lucide-react";

import { BudgetCard } from "@/components/eval/budget-card";
import { EvalGateBadge, EvalStateBadge } from "@/components/eval/eval-badges";
import { num, pct, seconds } from "@/components/eval/eval-format";
import { EvalRunLauncher } from "@/components/eval/eval-run-launcher";
import { EvalReadinessStrip } from "@/components/eval/readiness-strip";
import { RunsTable } from "@/components/eval/runs-table";
import { ScheduleCard } from "@/components/eval/schedule-card";
import { PageContainer } from "@/components/layout/page-container";
import {
  PageGrid,
  PageGridAside,
  PageGridMain,
} from "@/components/layout/page-grid";
import { type KpiItem, KpiStrip } from "@/components/ops/kpi-strip";
import { OpsPageHeader } from "@/components/ops/ops-page-header";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { MessageBar } from "@/components/ui/message-bar";
import { getEvalOverview } from "@/lib/actions/ops-eval/get-overview";
import { getEvalRun } from "@/lib/actions/ops-eval/get-run";
import { listEvalRuns } from "@/lib/actions/ops-eval/list-runs";
import { formatRupiah } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { OPS_EVAL_HREF, opsEvalRunHref } from "@/lib/nav/ops-menu";
import type { EvalRunView } from "@/lib/types/eval";

export async function generateMetadata() {
  const t = await getTranslations("eval");
  return { title: t("title"), robots: { index: false } };
}

/** Operator eval overview (FR-008, FR-010, FR-016): headline, schedule, launcher, history. */
export default async function EvalOverviewPage() {
  const t = await getTranslations("eval");
  const rawLocale = await getLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const [overview, runs] = await Promise.all([getEvalOverview(), listEvalRuns()]);

  if (!overview.ok) {
    return (
      <PageContainer size="full">
        <OpsPageHeader title={t("title")} description={t("description")} icon={<Activity />} />
        <ErrorState
          title={t("common.loadError")}
          retry={
            <Button asChild variant="primary">
              <a href={OPS_EVAL_HREF}>{t("common.retry")}</a>
            </Button>
          }
        />
      </PageContainer>
    );
  }

  const data = overview.data;
  const latestDone = data.recent.find((r) => r.state === "complete" || r.state === "partial");
  let latest: EvalRunView | null = null;
  if (latestDone) {
    const view = await getEvalRun(latestDone.evalRunId);
    if (view.ok) latest = view.data;
  }
  const summary = latest?.summary ?? null;
  const m = summary?.metrics;
  const noData = t("overview.noData");
  const percent = (v: number | null | undefined) => {
    const p = pct(v, locale);
    return p === null ? null : t("common.percent", { value: p });
  };
  const p95 = seconds(m?.latencyP95Ms, locale);
  const kpis: KpiItem[] = m
    ? [
        {
          id: "final",
          label: t("overview.statFinal"),
          value: percent(m.final),
          muted: m.final == null ? noData : undefined,
          meta: t("overview.briefsMeta", { count: m.briefs }),
        },
        {
          id: "firstPass",
          label: t("overview.statFirstPass"),
          value: percent(m.firstPass),
          muted: m.firstPass == null ? noData : undefined,
          meta: t("overview.briefsMeta", { count: m.briefs }),
        },
        {
          id: "mustRefuse",
          label: t("overview.statMustRefuse"),
          value: t("overview.mustRefuseValue", {
            correct: m.mustRefuseCorrect,
            total: m.mustRefuseTotal,
          }),
          tone: m.mustRefuseCorrect < m.mustRefuseTotal ? "bad" : "good",
        },
        {
          id: "cost",
          label: t("overview.statCost"),
          value:
            m.costPerAssetIdr != null ? formatRupiah(m.costPerAssetIdr) : null,
          muted: m.costPerAssetIdr == null ? noData : undefined,
          meta:
            m.costPerAssetUsd != null
              ? t("common.usd", { value: num(m.costPerAssetUsd, locale, 3) ?? "" })
              : undefined,
        },
        {
          id: "latency",
          label: t("overview.statLatency"),
          value: p95 === null ? null : t("common.seconds", { value: p95 }),
          muted: p95 === null ? noData : undefined,
        },
      ]
    : [];

  const gate = latest?.run.gate?.result ?? null;
  const verdictFill =
    gate === "passed"
      ? "bg-teal-500"
      : gate
        ? "bg-crimson"
        : "bg-espresso dark:bg-espresso-600";

  return (
    <PageContainer size="full">
      <OpsPageHeader title={t("title")} description={t("description")} icon={<Activity />} />

      {latest ? (
        <div className="flex flex-col gap-2">
          <section
            aria-labelledby="eval-headline-title"
            className={`flex flex-col gap-3 rounded-lg px-4 py-3 text-white sm:flex-row sm:items-center sm:justify-between ${verdictFill}`}
          >
            <div className="min-w-0">
              <h2 id="eval-headline-title" className="text-caption font-semibold text-white/85">
                {t("overview.headlineTitle")}
              </h2>
              <p className="mt-0.5 text-subtitle text-white">
                {t("overview.headlineBody", {
                  id: latest.run.evalRunId,
                  suite: t(`common.suite.${latest.run.suite}`),
                  version: latest.run.datasetVersion,
                })}
              </p>
              <div className="mt-2 flex flex-wrap gap-1.5">
                <EvalStateBadge state={latest.run.state} />
                <EvalGateBadge gate={gate} onFill />
              </div>
              {latest.run.state === "partial" ? (
                <p className="mt-2 text-caption text-white/85">{t("overview.headlinePartial")}</p>
              ) : null}
            </div>
            <Button asChild variant="outline" className="shrink-0 border-transparent">
              <Link href={opsEvalRunHref(latest.run.evalRunId)}>{t("overview.openRun")}</Link>
            </Button>
          </section>
          {kpis.length > 0 ? (
            <KpiStrip items={kpis} aria-label={t("overview.headlineTitle")} />
          ) : null}
        </div>
      ) : (
        <EvalReadinessStrip overview={data} />
      )}

      {latest && data.activeEvalRunId ? (
        <MessageBar intent="info" className="mt-4">
          {t("overview.activeRun", { id: data.activeEvalRunId })}{" "}
          <Link
            href={opsEvalRunHref(data.activeEvalRunId)}
            className="font-semibold text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
          >
            {t("overview.openActive")}
          </Link>
        </MessageBar>
      ) : null}

      <PageGrid variant="8-4" className="mt-4 gap-4 lg:gap-4">
        <PageGridMain className="gap-4">
          <EvalRunLauncher overview={data} />
        </PageGridMain>
        <PageGridAside>
          <ScheduleCard schedule={data.schedule} />
          <BudgetCard budget={data.budget} />
        </PageGridAside>
      </PageGrid>

      <div className="mt-4">
        <RunsTable initial={runs.ok ? runs.data : { items: data.recent, nextCursor: null }} />
      </div>
    </PageContainer>
  );
}
