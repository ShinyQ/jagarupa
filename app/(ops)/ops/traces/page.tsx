import { getTranslations } from "next-intl/server";
import { redirect } from "next/navigation";

import { Route } from "lucide-react";

import {
  type RecentRunRow,
  RecentRunsTable,
} from "@/components/eval/recent-runs-table";
import { PageContainer } from "@/components/layout/page-container";
import { ShopActivityTable } from "@/components/ops/shop-activity-table";
import { OpsPageHeader } from "@/components/ops/ops-page-header";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { MessageBar } from "@/components/ui/message-bar";
import { readSession } from "@/lib/actions/auth/auth.repository";
import { getEvalRun } from "@/lib/actions/ops-eval/get-run";
import { listEvalRuns } from "@/lib/actions/ops-eval/list-runs";
import { listOpsTenantHealth } from "@/lib/actions/ops-health/list-tenants";
import { hasPlatformOps } from "@/lib/auth/ops";
import { parseOpsSearchParams } from "@/lib/health/query-params";
import { OPS_TRACES_HREF, opsTraceHref } from "@/lib/nav/ops-menu";
import { TRACE_RUN_ID_PATTERN } from "@/lib/types/eval";

export async function generateMetadata() {
  const t = await getTranslations("trace.lookup");
  return { title: t("title"), robots: { index: false } };
}

/** Eval runs read for the recent list; their brief executions are real runs. */
const RECENT_EVALS = 3;
const RECENT_ROWS = 25;

async function recentRuns(): Promise<{ rows: RecentRunRow[]; failed: boolean }> {
  const page = await listEvalRuns();
  if (!page.ok) return { rows: [], failed: true };
  const views = await Promise.all(
    page.data.items.slice(0, RECENT_EVALS).map((r) => getEvalRun(r.evalRunId)),
  );
  const rows = views.flatMap((view) =>
    view.ok
      ? view.data.run.briefs.flatMap((b) =>
          b.runId && TRACE_RUN_ID_PATTERN.test(b.runId)
            ? [
                {
                  runId: b.runId,
                  evalRunId: view.data.run.evalRunId,
                  briefId: b.briefId,
                  engineId: b.engineId,
                  state: b.state,
                  startedAt: view.data.run.startedAt,
                },
              ]
            : [],
        )
      : [],
  );
  return { rows: rows.slice(0, RECENT_ROWS), failed: false };
}

/**
 * Trace lookup by run id (016 FR-045) above a recent-runs table so an
 * operator can open a trace without typing; the timeline lives at
 * `/ops/traces/[runId]`.
 */
export default async function TraceLookupPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  // Layouts and pages render in parallel: never call the operator paths
  // for a session the layout refuses (it reports the refusal itself).
  const session = await readSession();
  if (!hasPlatformOps(session)) return null;

  const sp = await searchParams;
  const runId = typeof sp.runId === "string" ? sp.runId.trim() : "";
  if (runId && TRACE_RUN_ID_PATTERN.test(runId)) redirect(opsTraceHref(runId));
  const [t, recent, shops] = await Promise.all([
    getTranslations("trace.lookup"),
    recentRuns(),
    listOpsTenantHealth(parseOpsSearchParams({}).filters, "lastActivityAt", 1, 10),
  ]);

  return (
    <PageContainer size="full">
      <OpsPageHeader title={t("title")} description={t("description")} icon={<Route />} />
      <form
        action={OPS_TRACES_HREF}
        method="get"
        className="flex flex-col gap-2 rounded-lg border border-neutral-stroke2 bg-card p-4 sm:flex-row sm:items-end md:px-5"
      >
        <div className="flex min-w-0 flex-1 flex-col gap-1 sm:max-w-md">
          <Label htmlFor="ops-trace-run">{t("runIdLabel")}</Label>
          <Input
            id="ops-trace-run"
            name="runId"
            defaultValue={runId}
            placeholder={t("runIdPlaceholder")}
            pattern="r-[0-9A-Za-z]{10,40}"
            required
            className="font-mono"
          />
        </div>
        <Button type="submit" variant="primary">
          {t("open")}
        </Button>
      </form>
      {runId ? (
        <MessageBar intent="error" className="mt-4">
          {t("invalid")}
        </MessageBar>
      ) : null}
      <div className="mt-4 flex flex-col gap-4">
        <RecentRunsTable rows={recent.rows} failed={recent.failed} />
        {shops.ok ? <ShopActivityTable rows={shops.data.items} /> : null}
      </div>
    </PageContainer>
  );
}
