import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ArrowLeft, ExternalLink } from "lucide-react";

import { TraceTimeline } from "@/components/eval/trace-timeline";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { MessageBar } from "@/components/ui/message-bar";
import { getRunTrace } from "@/lib/actions/ops-eval/get-trace";
import { localizeError } from "@/lib/i18n/error-message";
import { OPS_EVAL_HREF } from "@/lib/nav/ops-menu";

export async function generateMetadata() {
  const t = await getTranslations("trace");
  return { title: t("title"), robots: { index: false } };
}

/** End-to-end trace of one run, operators only (FR-045, FR-046). */
export default async function RunTracePage({
  params,
}: {
  params: Promise<{ runId: string }>;
}) {
  const { runId } = await params;
  const t = await getTranslations("trace");
  const te = await getTranslations("errors");
  const trace = await getRunTrace(runId);

  return (
    <PageContainer size="full">
      <div className="pt-3">
        <Link
          href={OPS_EVAL_HREF}
          className="-ml-2 inline-flex min-h-11 items-center gap-1 rounded-sm px-2 text-body text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          <ArrowLeft aria-hidden strokeWidth={1.5} className="size-4" />
          {t("back")}
        </Link>
      </div>
      <PageHeader
        className="pt-1 md:pt-1"
        title={t("title")}
        description={t("description")}
        meta={
          trace.ok ? (
            <span className="font-mono text-caption text-neutral-fg2">
              {t("meta", { runId: trace.data.runId, traceId: trace.data.traceId })}
            </span>
          ) : undefined
        }
        actions={
          trace.ok && trace.data.portalUrl ? (
            <Button asChild variant="outline" className="min-h-11">
              <a href={trace.data.portalUrl} target="_blank" rel="noreferrer">
                <ExternalLink aria-hidden />
                {t("portal")}
              </a>
            </Button>
          ) : undefined
        }
      />
      {!trace.ok ? (
        <MessageBar intent={trace.error.code === "TRACE_EXPIRED" ? "warning" : "error"} layout="multiline">
          {localizeError(te, trace.error)}
        </MessageBar>
      ) : trace.data.spans.length === 0 ? (
        <EmptyState title={t("empty")} className="rounded-lg border border-neutral-stroke2 bg-card" />
      ) : (
        <>
          {trace.data.truncated ? (
            <MessageBar intent="info" className="mb-3">
              {t("truncated")}
            </MessageBar>
          ) : null}
          <Card>
            <div className="border-b border-neutral-stroke2 px-4 py-2 text-caption text-neutral-fg3">
              {t("spans", { count: trace.data.spans.length })}
            </div>
            <TraceTimeline spans={trace.data.spans} />
          </Card>
        </>
      )}
    </PageContainer>
  );
}
