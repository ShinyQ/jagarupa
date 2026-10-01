"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { Activity } from "lucide-react";

import { RequestHistory } from "@/components/approval/request-history";
import { Button } from "@/components/ui/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { type AuditRow, type AuditTable, buildAuditSections, recordHeaderRows } from "@/lib/audit/record-view";
import type { AssetAuditRecord } from "@/lib/types/audit";
import { cn } from "@/lib/utils";

import { ChainVerifyCard, type VerifyChainAction } from "./chain-status-badge";
import { type ExportAuditAction, ExportButtons } from "./export-buttons";
import { useAuditText } from "./use-audit-text";

function Rows({ rows }: { rows: AuditRow[] }) {
  if (rows.length === 0) return null;
  return (
    <dl className="flex flex-col divide-y divide-neutral-stroke2">
      {rows.map((row) => (
        <div key={row.label} className="flex flex-col gap-0.5 py-2 sm:flex-row sm:gap-4">
          <dt className="shrink-0 text-caption text-neutral-fg3 sm:w-48">{row.label}</dt>
          <dd
            className={cn(
              "min-w-0 flex-1 text-body text-neutral-fg1",
              row.mono && "font-mono text-caption break-all whitespace-pre-wrap",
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
      {table.title ? <h4 className="text-caption font-semibold text-neutral-fg2">{table.title}</h4> : null}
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
                <TableCell colSpan={table.columns.length} className="text-neutral-fg3">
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
                        mono.has(column) ? "max-w-56 font-mono text-caption break-all" : "max-w-64 break-words",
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
    <div className="flex flex-col gap-4">
      <section className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4">
        <Rows rows={recordHeaderRows(record, text)} />
        {showExport ? (
          <ExportButtons approvalId={record.request.approvalId} exportAction={exportAction} />
        ) : null}
        {operator?.traceHref ? (
          <div>
            <Button asChild variant="outline" className="min-h-11">
              <Link href={operator.traceHref}>
                <Activity aria-hidden />
                {t("ops.openTrace")}
              </Link>
            </Button>
          </div>
        ) : null}
      </section>

      {showVerify ? <ChainVerifyCard verifyAction={verifyAction} /> : null}

      <section className="rounded-lg border border-neutral-stroke2 bg-card p-4">
        <RequestHistory entries={record.decisions} headingLevel={2} />
      </section>

      {sections.map((section) => (
        <section
          key={section.id}
          aria-labelledby={`audit-section-${section.id}`}
          className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4"
        >
          <h2 id={`audit-section-${section.id}`} className="text-subtitle font-semibold text-neutral-fg1">
            {section.title}
          </h2>
          <Rows rows={section.rows} />
          {section.id === "request"
            ? null
            : section.tables.map((table, index) => (
                <DataTable key={index} table={table} empty={t("values.none")} />
              ))}
        </section>
      ))}
    </div>
  );
}
