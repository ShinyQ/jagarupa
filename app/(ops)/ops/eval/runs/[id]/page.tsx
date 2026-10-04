import { getLocale, getTranslations } from "next-intl/server";
import Link from "next/link";

import { ExternalLink, Tags } from "lucide-react";

import { EvalGateBadge, EvalStateBadge } from "@/components/eval/eval-badges";
import { num, pct, seconds } from "@/components/eval/eval-format";
import { ResultsTable } from "@/components/eval/results-table";
import { RunProgress } from "@/components/eval/run-progress";
import { PageContainer } from "@/components/layout/page-container";
import { OpsPageHeader } from "@/components/ops/ops-page-header";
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

  const back = { href: OPS_EVAL_HREF, label: t("run.back") };

  if (!view.ok) {
    return (
      <PageContainer size="full">
        <OpsPageHeader title={t("run.title", { id })} back={back} />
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

  const secondary: Array<{
    key: string;
    label: string;
    value: string | number;
    hint?: string;
    bad?: boolean;
  }> = m
    ? [
        { key: "rubric", label: t("run.rubric"), value: num(m.rubricScore, locale, 1) ?? none },
        { key: "slop", label: t("run.slop"), value: num(m.slopMean, locale, 1) ?? none },
        { key: "fidelity", label: t("run.fidelity"), value: percent(m.fidelityPassRate) },
        { key: "loops", label: t("run.loops"), value: num(m.avgLoops, locale, 2) ?? none },
        { key: "safety", label: t("run.safety"), value: m.safetyViolations, bad: m.safetyViolations > 0 },
        {
          key: "p50",
          label: t("run.latencyP50"),
          value: p50 === null ? none : t("common.seconds", { value: p50 }),
        },
        {
          key: "p95",
          label: t("overview.statLatency"),
          value: p95 === null ? none : t("common.seconds", { value: p95 }),
        },
        {
          key: "cost",
          label: t("overview.statCost"),
          value: m.costPerAssetIdr != null ? formatRupiah(m.costPerAssetIdr) : none,
          hint:
            m.costPerAssetUsd != null
              ? t("common.usd", { value: num(m.costPerAssetUsd, locale, 3) ?? "" })
              : undefined,
        },
      ]
    : [];

  return (
    <PageContainer size="full">
      <OpsPageHeader
        back={back}
        title={<span className="font-mono">{t("run.title", { id: run.evalRunId })}</span>}
        description={t("run.meta", { version: run.datasetVersion, code: run.codeVersion || none })}
        meta={
          <>
            <EvalStateBadge state={run.state} />
            <EvalGateBadge gate={run.gate?.result ?? null} />
            <Badge appearance="tint" color="neutral">
              {t(`common.suite.${run.suite}`)}
            </Badge>
            <Badge appearance="tint" color="neutral">
              {t(`common.trigger.${run.trigger}`)}
            </Badge>
          </>
        }
        actions={
          done ? (
            <>
              {run.foundry?.reportUrl ? (
                <Button asChild variant="subtle">
                  <a href={run.foundry.reportUrl} target="_blank" rel="noreferrer">
                    <ExternalLink aria-hidden />
                    {t("run.foundryReport")}
                  </a>
                </Button>
              ) : null}
              <Button asChild variant="outline">
                <Link href={opsLabelsHref(run.evalRunId)}>
                  <Tags aria-hidden />
                  {t("run.label")}
                </Link>
              </Button>
            </>
          ) : undefined
        }
      />

      <RunProgress run={run} />

      <section aria-labelledby="run-summary-title" className="mt-5">
        <h2 id="run-summary-title" className="text-subtitle text-neutral-fg1">
          {t("run.summaryTitle")}
        </h2>
        {!summary || !m ? (
          <MessageBar intent="info" className="mt-2">
            {t("run.summaryNone")}
          </MessageBar>
        ) : (
          <>
            <div className="mt-3 grid grid-cols-2 gap-3 xl:grid-cols-4">
              <StatCard
                label={t("overview.statFinal")}
                value={percent(m.final)}
                tone="teal"
                valueClassName="text-title2"
              />
              <StatCard
                label={t("overview.statFirstPass")}
                value={percent(m.firstPass)}
                tone="espresso"
                valueClassName="text-title2"
              />
              <StatCard
                label={t("overview.statMustRefuse")}
                tone={m.mustRefuseCorrect < m.mustRefuseTotal ? "red" : "teal"}
                value={t("overview.mustRefuseValue", { correct: m.mustRefuseCorrect, total: m.mustRefuseTotal })}
                valueClassName="text-title2"
              />
              <StatCard
                label={t("run.agreement")}
                tone="espresso"
                value={num(summary.agreement.kappa, locale, 2) ?? none}
                valueClassName="text-title2"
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
            </div>
            <dl className="mt-3 grid grid-cols-2 gap-px overflow-hidden rounded-lg border border-neutral-stroke2 bg-neutral-stroke2 sm:grid-cols-4 xl:grid-cols-8">
              {secondary.map((item) => (
                <div
                  key={item.key}
                  className="flex min-w-0 flex-col gap-1 bg-card px-4 py-3"
                >
                  <dt className="truncate text-caption text-neutral-fg3">{item.label}</dt>
                  <dd
                    className={`truncate font-display text-title3 metric ${item.bad ? "text-status-danger-fg" : "text-neutral-fg1"}`}
                  >
                    {item.value}
                  </dd>
                  {item.hint ? (
                    <dd className="metric text-caption text-neutral-fg3">{item.hint}</dd>
                  ) : null}
                </div>
              ))}
            </dl>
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

      <section className="mt-5">
        {results.ok ? (
          <ResultsTable items={results.data.items} />
        ) : (
          <MessageBar intent="error">{localizeError(te, results.error)}</MessageBar>
        )}
      </section>
    </PageContainer>
  );
}
