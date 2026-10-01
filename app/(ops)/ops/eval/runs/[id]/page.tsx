import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft, ExternalLink, Tags } from "lucide-react";

import { EvalGateBadge, EvalStateBadge } from "@/components/eval/eval-badges";
import { num, pct, seconds } from "@/components/eval/eval-format";
import { ResultsTable } from "@/components/eval/results-table";
import { RunProgress } from "@/components/eval/run-progress";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { MessageBar } from "@/components/ui/message-bar";
import { StatCard } from "@/components/ui/stat-card";
import { getEvalResults } from "@/lib/actions/ops-eval/get-results";
import { getEvalRun } from "@/lib/actions/ops-eval/get-run";
import { localizeError } from "@/lib/i18n/error-message";
import { formatRupiah } from "@/lib/i18n/format";
import { DEFAULT_LOCALE, isLocale } from "@/lib/i18n/locale";
import { OPS_EVAL_HREF, opsLabelsHref } from "@/lib/nav/ops-menu";
import { EVAL_ACTIVE_STATES } from "@/lib/types/eval";

export async function generateMetadata({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const t = await getTranslations("eval.run");
  return { title: t("title", { id }), robots: { index: false } };
}

/** One eval run: live progress, summary and per-brief results (FR-016). */
export default async function EvalRunPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  const t = await getTranslations("eval");
  const te = await getTranslations("errors");
  const rawLocale = await getLocale();
  const locale = isLocale(rawLocale) ? rawLocale : DEFAULT_LOCALE;
  const [view, results] = await Promise.all([getEvalRun(id), getEvalResults(id)]);

  const back = (
    <Link
      href={OPS_EVAL_HREF}
      className="-ml-2 inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-body text-brand-foreground outline-hidden focus-ring hover:underline"
    >
      <ArrowLeft aria-hidden strokeWidth={1.5} className="size-4" />
      {t("run.back")}
    </Link>
  );

  if (!view.ok) {
    return (
      <PageContainer size="xl">
        <div className="pt-3">{back}</div>
        <ErrorState title={t("run.title", { id })} description={localizeError(te, view.error)} />
      </PageContainer>
    );
  }

  const { run, summary } = view.data;
  const m = summary?.metrics;
  const none = t("common.noValue");
  const percent = (v: number | null | undefined) => {
    const p = pct(v, locale);
    return p === null ? none : t("common.percent", { value: p });
  };
  const done = !EVAL_ACTIVE_STATES.includes(run.state);
  const p50 = seconds(m?.latencyP50Ms, locale);
  const p95 = seconds(m?.latencyP95Ms, locale);

  return (
    <PageContainer size="xl">
      <div className="pt-3">{back}</div>
      <PageHeader
        className="pt-1 md:pt-1"
        title={t("run.title", { id: run.evalRunId })}
        description={t("run.meta", { version: run.datasetVersion, code: run.codeVersion || none })}
        meta={
          <>
            <Badge appearance="outline" color="neutral">
              {t(`common.suite.${run.suite}`)}
            </Badge>
            <Badge appearance="outline" color="neutral">
              {t(`common.trigger.${run.trigger}`)}
            </Badge>
            <EvalStateBadge state={run.state} />
            <EvalGateBadge gate={run.gate?.result ?? null} />
          </>
        }
        actions={
          done ? (
            <>
              <Button asChild variant="outline" className="min-h-11">
                <Link href={opsLabelsHref(run.evalRunId)}>
                  <Tags aria-hidden />
                  {t("run.label")}
                </Link>
              </Button>
              {run.foundry?.reportUrl ? (
                <Button asChild variant="subtle" className="min-h-11">
                  <a href={run.foundry.reportUrl} target="_blank" rel="noreferrer">
                    <ExternalLink aria-hidden />
                    {t("run.foundryReport")}
                  </a>
                </Button>
              ) : null}
            </>
          ) : undefined
        }
      />

      <RunProgress run={run} />

      <section className="mt-4">
        <h2 className="text-subtitle font-semibold text-neutral-fg1">{t("run.summaryTitle")}</h2>
        {!summary || !m ? (
          <MessageBar intent="info" className="mt-2">
            {t("run.summaryNone")}
          </MessageBar>
        ) : (
          <>
            <div className="mt-2 grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-4">
              <StatCard label={t("overview.statFinal")} value={percent(m.final)} tone="green" />
              <StatCard label={t("overview.statFirstPass")} value={percent(m.firstPass)} />
              <StatCard
                label={t("overview.statMustRefuse")}
                tone={m.mustRefuseCorrect < m.mustRefuseTotal ? "red" : "teal"}
                value={t("overview.mustRefuseValue", { correct: m.mustRefuseCorrect, total: m.mustRefuseTotal })}
              />
              <StatCard
                label={t("run.agreement")}
                tone="purple"
                value={num(summary.agreement.kappa, locale, 2) ?? none}
                hint={
                  summary.agreement.kappa === null
                    ? t("run.kappaNull", { n: summary.agreement.n })
                    : t("run.agreementValue", {
                        kappa: num(summary.agreement.kappa, locale, 2) ?? "",
                        n: summary.agreement.n,
                      })
                }
                footer={
                  <span className="text-caption text-neutral-fg3">
                    {t(`run.labelSource.${summary.agreement.labelSource === "judge_and_human" ? "judge_and_human" : "judge"}`)}
                  </span>
                }
              />
              <StatCard label={t("run.rubric")} value={num(m.rubricScore, locale, 1) ?? none} />
              <StatCard label={t("run.slop")} value={num(m.slopMean, locale, 1) ?? none} />
              <StatCard label={t("run.fidelity")} value={percent(m.fidelityPassRate)} />
              <StatCard label={t("run.loops")} value={num(m.avgLoops, locale, 2) ?? none} />
              <StatCard
                label={t("run.safety")}
                tone={m.safetyViolations > 0 ? "red" : "green"}
                value={m.safetyViolations}
              />
              <StatCard
                label={t("run.latencyP50")}
                value={p50 === null ? none : t("common.seconds", { value: p50 })}
              />
              <StatCard
                label={t("overview.statLatency")}
                value={p95 === null ? none : t("common.seconds", { value: p95 })}
              />
              <StatCard
                label={t("overview.statCost")}
                tone="orange"
                value={m.costPerAssetIdr != null ? formatRupiah(m.costPerAssetIdr) : none}
                hint={
                  m.costPerAssetUsd != null
                    ? t("common.usd", { value: num(m.costPerAssetUsd, locale, 3) ?? "" })
                    : undefined
                }
              />
            </div>
            {summary.counts ? (
              <p className="mt-2 text-caption text-neutral-fg3">
                {t("run.counts", {
                  skipped: summary.counts.skipped,
                  unjudged: summary.counts.unjudged,
                  falseRefusals: summary.counts.falseRefusals,
                })}
              </p>
            ) : null}
          </>
        )}
      </section>

      <section className="mt-4">
        {results.ok ? (
          <ResultsTable items={results.data.items} />
        ) : (
          <MessageBar intent="error">{localizeError(te, results.error)}</MessageBar>
        )}
      </section>
    </PageContainer>
  );
}
