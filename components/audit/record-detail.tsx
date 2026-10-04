"use client";

import Link from "next/link";

import { Activity } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  type AuditRow,
  type AuditTable,
  buildAuditSections,
  recordHeaderRows,
} from "@/lib/audit/record-view";
import type { AssetAuditRecord } from "@/lib/types/audit";
import { cn } from "@/lib/utils";

import { ChainVerifyCard, type VerifyChainAction } from "./chain-status-badge";
import { DecisionTimeline } from "./decision-timeline";
import { type ExportAuditAction, ExportButtons } from "./export-buttons";
import { useAuditText } from "./use-audit-text";

function Rows({
  rows,
  stacked = false,
}: {
  rows: AuditRow[];
  stacked?: boolean;
}) {
  if (rows.length === 0) return null;
  return (
    <dl className="flex flex-col divide-y divide-neutral-stroke2">
      {rows.map((row) => (
        <div
          key={row.label}
          className={cn(
            "flex flex-col gap-0.5 py-2",
            !stacked && "sm:flex-row sm:gap-4",
          )}
        >
          <dt
            className={cn(
              "shrink-0 text-caption text-neutral-fg3",
              !stacked && "sm:w-48",
            )}
          >
            {row.label}
          </dt>
          <dd
            className={cn(
              "min-w-0 flex-1 text-body text-neutral-fg1",
              row.mono &&
                "font-mono text-caption break-all whitespace-pre-wrap text-neutral-fg2",
            )}
          >
            {row.value}
          </dd>
        </div>
      ))}
    </dl>
  );
}

function DataTable({ table, empty }: { table: AuditTable; empty: string }) {
  const mono = new Set(table.monoColumns ?? []);
  return (
    <div className="flex flex-col gap-1">
      {table.title ? (
        <h3 className="text-caption font-semibold text-neutral-fg2">
          {table.title}
        </h3>
      ) : null}
      <div className="overflow-hidden rounded-md border border-neutral-stroke2">
        <Table>
          <TableHeader>
            <TableRow>
              {table.columns.map((column) => (
                <TableHead key={column}>{column}</TableHead>
              ))}
            </TableRow>
          </TableHeader>
          <TableBody>
            {table.rows.length === 0 ? (
              <TableRow>
                <TableCell
                  colSpan={table.columns.length}
                  className="text-neutral-fg3"
                >
                  {empty}
                </TableCell>
              </TableRow>
            ) : (
              table.rows.map((cells, index) => (
                <TableRow key={index}>
                  {cells.map((cell, column) => (
                    <TableCell
                      key={column}
                      className={cn(
                        "align-top",
                        mono.has(column)
                          ? "max-w-56 font-mono text-caption break-all"
                          : "max-w-64 break-words",
                      )}
                    >
                      {cell}
                    </TableCell>
                  ))}
                </TableRow>
              ))
            )}
          </TableBody>
        </Table>
      </div>
    </div>
  );
}

/**
 * Asset audit record (010 US3, FR-040, FR-042): every recorded field, the
 * decision history of its request, chain position and exports. Deleted
 * library assets keep their reference and hash with "berkas sudah dihapus".
 * `operator` (016 FR-045) is the read-only operator view: "Buka trace" when
 * the record carries a run trace id; exports and chain verification appear
 * only when the operator page passes its own actions (010 T085), otherwise
 * the seller actions are used.
 */
export function RecordDetail({
  record,
  operator,
  verifyAction,
  exportAction,
}: {
  record: AssetAuditRecord;
  operator?: { traceHref: string | null };
  verifyAction?: VerifyChainAction;
  exportAction?: ExportAuditAction;
}) {
  const t = useTranslations("audit");
  const text = useAuditText();
  const sections = buildAuditSections(record, text);
  const showExport = !operator || !!exportAction;
  const showVerify = !operator || !!verifyAction;

  return (
    <div className="flex flex-col gap-4 lg:grid lg:grid-cols-[minmax(0,1fr)_minmax(320px,380px)] lg:items-start lg:gap-6">
      <div className="flex flex-col gap-4 lg:col-start-2 lg:row-start-1">
        <section className="flex flex-col gap-4 rounded-lg border border-neutral-stroke2 bg-card p-4 md:p-5">
          <Rows rows={recordHeaderRows(record, text)} stacked />
          {showExport ? (
            <ExportButtons
              approvalId={record.request.approvalId}
              exportAction={exportAction}
            />
          ) : null}
          {operator?.traceHref ? (
            <div>
              <Button asChild variant="outline">
                <Link href={operator.traceHref}>
                  <Activity aria-hidden />
                  {t("ops.openTrace")}
                </Link>
              </Button>
            </div>
          ) : null}
        </section>

        <section className="rounded-lg border border-neutral-stroke2 bg-card p-4 md:p-5">
          <DecisionTimeline entries={record.decisions} headingLevel={2} />
        </section>

        {showVerify ? <ChainVerifyCard verifyAction={verifyAction} /> : null}
      </div>

      <div className="flex flex-col gap-4 lg:col-start-1 lg:row-start-1">
        {sections.map((section) => (
          <section
            key={section.id}
            aria-labelledby={`audit-section-${section.id}`}
            className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4 md:p-5"
          >
            <h2
              id={`audit-section-${section.id}`}
              className="text-subtitle text-neutral-fg1"
            >
              {section.title}
            </h2>
            <Rows rows={section.rows} />
            {section.id === "request"
              ? null
              : section.tables.map((table, index) => (
                  <DataTable
                    key={index}
                    table={table}
                    empty={t("values.none")}
                  />
                ))}
          </section>
        ))}
      </div>
    </div>
  );
}
