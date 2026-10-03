"use client";

import { useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";

import {
  DataTableScrollRegion,
  DataTableShell,
} from "@/components/data/data-table-shell";
import { PaginationBar } from "@/components/data/pagination-bar";
import { denseLink, denseTable } from "@/components/ops/dense";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { MessageBar } from "@/components/ui/message-bar";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { listEvalRuns } from "@/lib/actions/ops-eval/list-runs";
import { formatDateTime } from "@/lib/i18n/format";
import { opsEvalRunHref } from "@/lib/nav/ops-menu";
import type { EvalRunPage, EvalRunRow } from "@/lib/types/eval";
import { cn } from "@/lib/utils";

import { EvalGateBadge, EvalStateBadge } from "./eval-badges";
import { useAppLocale } from "./use-app-locale";

const PAGE_SIZE = 10;

/** Eval history (DataTableShell + PaginationBar); the api pages with a cursor. */
export function RunsTable({ initial }: { initial: EvalRunPage }) {
  const t = useTranslations("eval");
  const locale = useAppLocale();
  const [items, setItems] = useState<EvalRunRow[]>(initial.items);
  const [cursor, setCursor] = useState(initial.nextCursor);
  const [page, setPage] = useState(1);
  const [failed, setFailed] = useState(false);
  const [pending, startTransition] = useTransition();

  function loadMore() {
    if (!cursor) return;
    setFailed(false);
    startTransition(async () => {
      const res = await listEvalRuns({ cursor });
      if (!res.ok) {
        setFailed(true);
        return;
      }
      setItems((prev) => [...prev, ...res.data.items]);
      setCursor(res.data.nextCursor);
      setPage(Math.floor(items.length / PAGE_SIZE) + 1);
    });
  }

  const visible = items.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
  const when = (value: string | null) =>
    value ? formatDateTime(value, locale) : t("common.noValue");

  return (
    <DataTableShell
      title={t("runs.title")}
      description={t("runs.description")}
      headerActions={
        cursor ? (
          <Button type="button" variant="outline" size="sm" disabled={pending} onClick={loadMore}>
            {t("runs.loadMore")}
          </Button>
        ) : null
      }
      footer={
        items.length > 0 ? (
          <PaginationBar
            page={page}
            pageSize={PAGE_SIZE}
            totalItems={items.length}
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
      {failed ? (
        <MessageBar intent="error" className="m-3">
          {t("common.loadError")}
        </MessageBar>
      ) : null}
      {items.length === 0 ? (
        <EmptyState title={t("runs.empty")} description={t("description")} size="sm" />
      ) : (
        <DataTableScrollRegion>
          <Table className={denseTable}>
            <TableHeader>
              <TableRow>
                <TableHead>{t("runs.colRun")}</TableHead>
                <TableHead>{t("runs.colSuite")}</TableHead>
                <TableHead>{t("runs.colTrigger")}</TableHead>
                <TableHead>{t("runs.colState")}</TableHead>
                <TableHead>{t("runs.colGate")}</TableHead>
                <TableHead>{t("runs.colDataset")}</TableHead>
                <TableHead>{t("runs.colStarted")}</TableHead>
                <TableHead>{t("runs.colCompleted")}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {visible.map((row) => (
                <TableRow key={row.evalRunId}>
                  <TableCell>
                    <Link
                      href={opsEvalRunHref(row.evalRunId)}
                      className={cn(denseLink, "font-mono text-[13px] font-medium")}
                    >
                      {row.evalRunId}
                    </Link>
                  </TableCell>
                  <TableCell>{t(`common.suite.${row.suite}`)}</TableCell>
                  <TableCell>{t(`common.trigger.${row.trigger}`)}</TableCell>
                  <TableCell>
                    <EvalStateBadge state={row.state} />
                  </TableCell>
                  <TableCell>
                    <EvalGateBadge gate={row.gate} />
                  </TableCell>
                  <TableCell className="font-mono text-[13px]">{row.datasetVersion}</TableCell>
                  <TableCell className="whitespace-nowrap text-neutral-fg2">{when(row.startedAt)}</TableCell>
                  <TableCell className="whitespace-nowrap text-neutral-fg2">{when(row.completedAt)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </DataTableScrollRegion>
      )}
    </DataTableShell>
  );
}
