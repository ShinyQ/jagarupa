import { getTranslations } from "next-intl/server";
import { redirect } from "next/navigation";

import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { MessageBar } from "@/components/ui/message-bar";
import { OPS_TRACES_HREF, opsTraceHref } from "@/lib/nav/ops-menu";
import { TRACE_RUN_ID_PATTERN } from "@/lib/types/eval";

export async function generateMetadata() {
  const t = await getTranslations("trace.lookup");
  return { title: t("title"), robots: { index: false } };
}

/** Trace lookup by run id (016 FR-045); the timeline lives at `/ops/traces/[runId]`. */
export default async function TraceLookupPage({
  searchParams,
}: {
  searchParams: Promise<Record<string, string | string[] | undefined>>;
}) {
  const sp = await searchParams;
  const runId = typeof sp.runId === "string" ? sp.runId.trim() : "";
  if (runId && TRACE_RUN_ID_PATTERN.test(runId)) redirect(opsTraceHref(runId));
  const t = await getTranslations("trace.lookup");

  return (
    <PageContainer size="lg">
      <PageHeader title={t("title")} description={t("description")} />
      <form
        action={OPS_TRACES_HREF}
        method="get"
        className="flex flex-col gap-2 rounded-lg border border-neutral-stroke2 bg-card p-4 sm:flex-row sm:items-end"
      >
        <div className="flex min-w-0 flex-1 flex-col gap-1">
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
        <Button type="submit" className="min-h-11">
          {t("open")}
        </Button>
      </form>
      {runId ? (
        <MessageBar intent="error" className="mt-4">
          {t("invalid")}
        </MessageBar>
      ) : null}
    </PageContainer>
  );
}
