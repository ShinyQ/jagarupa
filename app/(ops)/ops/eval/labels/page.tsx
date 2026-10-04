import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { Tags } from "lucide-react";

import { LabelQueue } from "@/components/eval/label-queue";
import { EvalReadinessStrip } from "@/components/eval/readiness-strip";
import { PageContainer } from "@/components/layout/page-container";
import { opsChip } from "@/components/ops/dense";
import { OpsPageHeader } from "@/components/ops/ops-page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import { getEvalOverview } from "@/lib/actions/ops-eval/get-overview";
import { getEvalResults } from "@/lib/actions/ops-eval/get-results";
import { listEvalRuns } from "@/lib/actions/ops-eval/list-runs";
import { requirePlatformOps } from "@/lib/auth/ops";
import { localizeError } from "@/lib/i18n/error-message";
import { OPS_EVAL_HREF, opsLabelsHref } from "@/lib/nav/ops-menu";
import { EVAL_RUN_ID_PATTERN } from "@/lib/types/eval";
import { cn } from "@/lib/utils";

export async function generateMetadata() {
  const t = await getTranslations("eval.labels");
  return { title: t("title"), robots: { index: false } };
}

const LABELABLE = new Set(["complete", "partial"]);

/** Human label queue for one completed eval run (FR-026). */
export default async function EvalLabelsPage({
  searchParams,
}: {
  searchParams: Promise<{ run?: string }>;
}) {
  const { run: requested } = await searchParams;
  const session = await requirePlatformOps();
  const t = await getTranslations("eval");
  const te = await getTranslations("errors");
  const runs = await listEvalRuns();
  const candidates = runs.ok ? runs.data.items.filter((r) => LABELABLE.has(r.state)).slice(0, 8) : [];
  const runId =
    requested && EVAL_RUN_ID_PATTERN.test(requested) ? requested : candidates[0]?.evalRunId;
  const [results, overview] = await Promise.all([
    runId ? getEvalResults(runId) : Promise.resolve(null),
    runId ? Promise.resolve(null) : getEvalOverview(),
  ]);

  const queue =
    results?.ok
      ? results.data.items.filter(
          (i) =>
            i.result.briefKind === "generative" &&
            i.thumbnails.length > 0 &&
            !i.result.humanLabels.some((l) => l.labelerId === session.userId),
        )
      : [];

  return (
    <PageContainer size="full">
      <OpsPageHeader
        title={t("labels.title")}
        description={t("labels.description")}
        icon={<Tags />}
      />
      {candidates.length > 0 ? (
        <nav
          aria-label={t("labels.runPicker")}
          className="-mx-4 mb-4 flex scrollbar-none items-center gap-1.5 overflow-x-auto px-4 md:mx-0 md:flex-wrap md:px-0"
        >
          <span className="mr-1 shrink-0 text-caption font-semibold text-neutral-fg3">
            {t("labels.runPicker")}
          </span>
          {candidates.map((r) => (
            <Link
              key={r.evalRunId}
              href={opsLabelsHref(r.evalRunId)}
              aria-current={r.evalRunId === runId ? "page" : undefined}
              className={cn(opsChip(r.evalRunId === runId), "shrink-0 font-mono font-medium")}
            >
              {r.evalRunId}
            </Link>
          ))}
        </nav>
      ) : null}
      {!runId && overview?.ok ? (
        <EvalReadinessStrip overview={overview.data} className="mb-4" />
      ) : null}
      {!runId ? (
        <EmptyState
          title={t("labels.noRun")}
          description={t("labels.noRunBody")}
          action={
            <Button asChild variant="primary">
              <Link href={OPS_EVAL_HREF}>{t("labels.goToEval")}</Link>
            </Button>
          }
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      ) : results && !results.ok ? (
        <MessageBar intent="error">{localizeError(te, results.error)}</MessageBar>
      ) : queue.length === 0 ? (
        <EmptyState
          title={t("labels.empty")}
          description={t("labels.emptyBody")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      ) : (
        <LabelQueue key={runId} items={queue} />
      )}
    </PageContainer>
  );
}
