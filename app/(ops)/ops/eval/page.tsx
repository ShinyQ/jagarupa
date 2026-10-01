import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { Activity, Coins, ShieldCheck, Timer, TrendingUp } from "lucide-react";

import { BudgetCard } from "@/components/eval/budget-card";
import { EvalGateBadge, EvalStateBadge } from "@/components/eval/eval-badges";
import { num, pct, seconds } from "@/components/eval/eval-format";
import { EvalRunLauncher } from "@/components/eval/eval-run-launcher";
import { RunsTable } from "@/components/eval/runs-table";
import { ScheduleCard } from "@/components/eval/schedule-card";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/error-state";
import { MessageBar } from "@/components/ui/message-bar";
import { StatCard } from "@/components/ui/stat-card";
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
      <PageContainer size="xl">
        <PageHeader title={t("title")} description={t("description")} />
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
  const none = t("common.noValue");
  const percent = (v: number | null | undefined) => {
    const p = pct(v, locale);
    return p === null ? none : t("common.percent", { value: p });
  };
  const p95 = seconds(m?.latencyP95Ms, locale);

  return (
    <PageContainer size="xl">
      <PageHeader title={t("title")} description={t("description")} />

      <section className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-5">
        <StatCard icon={TrendingUp} label={t("overview.statFinal")} value={percent(m?.final)} tone="green" />
        <StatCard icon={Activity} label={t("overview.statFirstPass")} value={percent(m?.firstPass)} />
        <StatCard
          icon={ShieldCheck}
          tone={m && m.mustRefuseCorrect < m.mustRefuseTotal ? "red" : "teal"}
          label={t("overview.statMustRefuse")}
          value={
            m
              ? t("overview.mustRefuseValue", { correct: m.mustRefuseCorrect, total: m.mustRefuseTotal })
              : none
          }
        />
        <StatCard
          icon={Coins}
          tone="orange"
          label={t("overview.statCost")}
          value={m?.costPerAssetIdr != null ? formatRupiah(m.costPerAssetIdr) : none}
          hint={
            m?.costPerAssetUsd != null
              ? t("common.usd", { value: num(m.costPerAssetUsd, locale, 3) ?? "" })
              : undefined
          }
        />
        <StatCard
          icon={Timer}
          tone="purple"
          label={t("overview.statLatency")}
          value={p95 === null ? none : t("common.seconds", { value: p95 })}
        />
      </section>

      <Card className="mt-4">
        <div className="flex flex-col gap-2 p-4 sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0">
            <h2 className="text-subtitle font-semibold text-neutral-fg1">{t("overview.headlineTitle")}</h2>
            {latest ? (
              <>
                <p className="mt-1 text-body text-neutral-fg2">
                  {t("overview.headlineBody", {
                    id: latest.run.evalRunId,
                    suite: t(`common.suite.${latest.run.suite}`),
                    version: latest.run.datasetVersion,
                  })}
                </p>
                <div className="mt-2 flex flex-wrap gap-2">
                  <EvalStateBadge state={latest.run.state} />
                  <EvalGateBadge gate={latest.run.gate?.result ?? null} />
                </div>
                {latest.run.state === "partial" ? (
                  <p className="mt-2 text-caption text-neutral-fg3">{t("overview.headlinePartial")}</p>
                ) : null}
              </>
            ) : (
              <p className="mt-1 text-body text-neutral-fg2">{t("overview.headlineNone")}</p>
            )}
          </div>
          {latest ? (
            <Button asChild variant="outline" className="min-h-11 shrink-0">
              <Link href={opsEvalRunHref(latest.run.evalRunId)}>{t("overview.openRun")}</Link>
            </Button>
          ) : null}
        </div>
      </Card>

      {data.activeEvalRunId ? (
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

      <div className="mt-4 grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <EvalRunLauncher overview={data} />
        </div>
        <div className="flex flex-col gap-4">
          <BudgetCard budget={data.budget} />
          <ScheduleCard schedule={data.schedule} />
        </div>
      </div>

      <div className="mt-4">
        <RunsTable initial={runs.ok ? runs.data : { items: data.recent, nextCursor: null }} />
      </div>
    </PageContainer>
  );
}
