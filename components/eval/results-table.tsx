"use client";

import { useMemo, useState } from "react";

import { useTranslations } from "next-intl";

import {
  DataTableScrollRegion,
  DataTableShell,
} from "@/components/data/data-table-shell";
import { PaginationBar } from "@/components/data/pagination-bar";
import { Badge, type BadgeColor } from "@/components/ui/badge";
import { EmptyState } from "@/components/ui/empty-state";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { formatRupiah } from "@/lib/i18n/format";
import type { EvalResultItem } from "@/lib/types/eval";

import { BriefResultSheet } from "./brief-result-sheet";
import { num, seconds } from "./eval-format";
import { EvalThumb } from "./eval-thumb";
import { useAppLocale } from "./use-app-locale";

const PAGE_SIZE = 15;

const OUTCOME_COLOR: Record<string, BadgeColor> = {
  passed: "success",
  needs_review: "warning",
  partial: "warning",
  refused: "informative",
  error: "danger",
};

/** Per-brief results with thumbnails; a row opens the brief result sheet (FR-016). */
export function ResultsTable({ items }: { items: EvalResultItem[] }) {
  const t = useTranslations("eval");
  const locale = useAppLocale();
  const [engine, setEngine] = useState("");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<EvalResultItem | null>(null);

  const engines = useMemo(
    () => [...new Set(items.map((i) => i.result.engineRequested))].sort(),
    [items],
  );
  const filtered = engine ? items.filter((i) => i.result.engineRequested === engine) : items;
  const visible = filtered.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  const none = t("common.noValue");

  return (
    <>
      <DataTableShell
        title={t("results.title")}
        description={t("results.description")}
        actions={
          engines.length > 1 ? (
            <label className="flex items-center gap-2 text-body text-neutral-fg2">
              {t("results.engineFilter")}
              <select
                value={engine}
                onChange={(e) => {
                  setEngine(e.target.value);
                  setPage(1);
                }}
                className="min-h-8 rounded-sm border border-neutral-stroke1 bg-card px-2 text-body text-neutral-fg1 outline-hidden focus-ring"
              >
                <option value="">{t("results.allEngines")}</option>
                {engines.map((e) => (
                  <option key={e} value={e}>
                    {e}
                  </option>
                ))}
              </select>
            </label>
          ) : null
        }
        footer={
          filtered.length > 0 ? (
            <PaginationBar
              page={page}
              pageSize={PAGE_SIZE}
              totalItems={filtered.length}
              onPageChange={setPage}
              labels={{
                range: (from, to, total) => t("runs.range", { from, to, total }),
                page: (p, pages) => t("runs.page", { page: p, pages }),
                previous: t("runs.previous"),
                next: t("runs.next"),
              }}
            />
          ) : null
        }
      >
        {filtered.length === 0 ? (
          <EmptyState title={t("results.empty")} description={t("results.description")} size="sm" />
        ) : (
          <DataTableScrollRegion>
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>{t("results.colThumb")}</TableHead>
                  <TableHead>{t("results.colBrief")}</TableHead>
                  <TableHead>{t("results.colEngine")}</TableHead>
                  <TableHead>{t("results.colOutcome")}</TableHead>
                  <TableHead>{t("results.colLoops")}</TableHead>
                  <TableHead>{t("results.colVerdict")}</TableHead>
                  <TableHead>{t("results.colBrand")}</TableHead>
                  <TableHead>{t("results.colSlop")}</TableHead>
                  <TableHead>{t("results.colJudge")}</TableHead>
                  <TableHead>{t("results.colLatency")}</TableHead>
                  <TableHead>{t("results.colCost")}</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {visible.map((item) => {
                  const r = item.result;
                  const thumb = item.thumbnails[0];
                  const latency = seconds(r.latencyMs, locale);
                  return (
                    <TableRow key={r.id}>
                      <TableCell>
                        <EvalThumb
                          src={thumb?.url}
                          alt={t("results.thumbAlt", { brief: r.briefId, channel: thumb?.channelId ?? "" })}
                          fallbackLabel={t("results.noThumb")}
                          className="size-12"
                        />
                      </TableCell>
                      <TableCell>
                        <button
                          type="button"
                          onClick={() => setOpen(item)}
                          aria-label={t("results.open", { brief: r.briefId })}
                          className="min-h-11 rounded-sm font-mono text-body text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
                        >
                          {r.briefId}
                        </button>
                      </TableCell>
                      <TableCell className="font-mono">{r.engineServed ?? r.engineRequested}</TableCell>
                      <TableCell>
                        <Badge appearance="tint" color={OUTCOME_COLOR[r.outcome ?? ""] ?? "neutral"}>
                          {t(`results.outcome.${r.outcome ?? "none"}`)}
                        </Badge>
                      </TableCell>
                      <TableCell className="metric">{r.loopsUsed ?? none}</TableCell>
                      <TableCell>
                        {r.finalGate ? t(`sheet.verdict.${r.finalGate.verdict}`) : none}
                      </TableCell>
                      <TableCell className="metric">{num(r.finalGate?.brandScore, locale, 1) ?? none}</TableCell>
                      <TableCell className="metric">{num(r.finalGate?.slopScore, locale, 1) ?? none}</TableCell>
                      <TableCell>
                        {r.judgment
                          ? r.judgment.pass
                            ? t("results.judgePass")
                            : t("results.judgeFail")
                          : t("results.judgeNone")}
                      </TableCell>
                      <TableCell className="metric whitespace-nowrap">
                        {latency === null ? none : t("common.seconds", { value: latency })}
                      </TableCell>
                      <TableCell className="metric whitespace-nowrap">
                        {r.costIdr != null ? formatRupiah(r.costIdr) : none}
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          </DataTableScrollRegion>
        )}
      </DataTableShell>
      <BriefResultSheet item={open} onOpenChange={(o) => !o && setOpen(null)} />
    </>
  );
}
