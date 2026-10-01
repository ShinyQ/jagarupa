import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { LabelQueue } from "@/components/eval/label-queue";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { EmptyState } from "@/components/ui/empty-state";
import { MessageBar } from "@/components/ui/message-bar";
import { getEvalResults } from "@/lib/actions/ops-eval/get-results";
import { listEvalRuns } from "@/lib/actions/ops-eval/list-runs";
import { requirePlatformOps } from "@/lib/auth/ops";
import { localizeError } from "@/lib/i18n/error-message";
import { opsLabelsHref } from "@/lib/nav/ops-menu";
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
  const results = runId ? await getEvalResults(runId) : null;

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
    <PageContainer size="lg">
      <PageHeader title={t("labels.title")} description={t("labels.description")} />
      {candidates.length > 0 ? (
        <nav aria-label={t("labels.runPicker")} className="mb-4 flex flex-wrap items-center gap-1.5">
          <span className="mr-1 text-body text-neutral-fg2">{t("labels.runPicker")}</span>
          {candidates.map((r) => (
            <Link
              key={r.evalRunId}
              href={opsLabelsHref(r.evalRunId)}
              aria-current={r.evalRunId === runId ? "page" : undefined}
              className={cn(
                "inline-flex min-h-8 items-center rounded-sm border px-2 font-mono text-caption outline-hidden focus-ring",
                r.evalRunId === runId
                  ? "border-brand-foreground bg-subtle-selected text-neutral-fg1"
                  : "border-neutral-stroke1 bg-card text-neutral-fg2 hover:bg-subtle-hover",
              )}
            >
              {r.evalRunId}
            </Link>
          ))}
        </nav>
      ) : null}
      {!runId ? (
        <EmptyState
          title={t("labels.noRun")}
          description={t("description")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      ) : results && !results.ok ? (
        <MessageBar intent="error">{localizeError(te, results.error)}</MessageBar>
      ) : queue.length === 0 ? (
        <EmptyState
          title={t("labels.empty")}
          description={t("labels.description")}
          className="rounded-lg border border-neutral-stroke2 bg-card"
        />
      ) : (
        <LabelQueue key={runId} items={queue} />
      )}
    </PageContainer>
  );
}
