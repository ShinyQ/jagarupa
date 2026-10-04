"use client";

import Link from "next/link";

import { useTranslations } from "next-intl";

import { DataTableShell } from "@/components/data/data-table-shell";
import { PaginationBar } from "@/components/data/pagination-bar";
import { badgeVariants } from "@/components/ui/badge";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import { AUDIT_HREF } from "@/lib/nav/seller-menu";
import { AUDIT_PAGE_SIZE, type AuditRecordSummary } from "@/lib/types/audit";

import { useAuditText } from "./use-audit-text";

/** Wide-screen audit record table with page controls (FR-042). */
export default function RecordTable({
  items,
  page,
  total,
  onPageChange,
  recordHrefBase = AUDIT_HREF,
  emptyText,
}: {
  items: AuditRecordSummary[];
  page: number;
  total: number;
  onPageChange: (page: number) => void;
  recordHrefBase?: string;
  emptyText?: string;
}) {
  const t = useTranslations("audit");
  const text = useAuditText();
  const approvers = (r: AuditRecordSummary) =>
    (r.approvers ?? []).map((a) => a.name).join(", ");

  return (
    <DataTableShell
      footer={
        <PaginationBar
          page={page}
          pageSize={AUDIT_PAGE_SIZE}
          totalItems={total}
          onPageChange={onPageChange}
          labels={{
            range: (from, to, count) =>
              t("pagination.range", { from, to, total: count }),
            page: (current, pages) =>
              t("pagination.page", { page: current, pages }),
            previous: t("pagination.previous"),
            next: t("pagination.next"),
          }}
        />
      }
    >
      {items.length === 0 ? (
        <p className="p-4 text-body text-neutral-fg2">
          {emptyText ?? t("empty")}
        </p>
      ) : (
        <Table aria-label={t("title")}>
          <TableHeader>
            <TableRow>
              <TableHead>{t("columns.title")}</TableHead>
              <TableHead>{t("columns.channel")}</TableHead>
              <TableHead>{t("columns.sealedAt")}</TableHead>
              <TableHead>{t("columns.approvers")}</TableHead>
              <TableHead className="text-right">
                {t("columns.majorCleared")}
              </TableHead>
              <TableHead className="text-right">{t("columns.seq")}</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.map((r) => (
              <TableRow key={r.recordId}>
                <TableCell className="max-w-64">
                  <Link
                    href={`${recordHrefBase}/${encodeURIComponent(r.recordId)}`}
                    className="inline-flex min-h-11 max-w-full items-center rounded-md font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
                  >
                    <span className="truncate">
                      {text.title(r.titleKey, r.titleParams)}
                    </span>
                  </Link>
                  {r.brandName ? (
                    <span className="block truncate text-caption text-neutral-fg3">
                      {r.brandName}
                    </span>
                  ) : null}
                  <span className="block truncate font-mono text-caption text-neutral-fg3">
                    {r.recordId}
                  </span>
                </TableCell>
                <TableCell>
                  <span
                    className={badgeVariants({
                      appearance: "tint",
                      color: "neutral",
                    })}
                  >
                    {text.channelLabel(r.channelId)}
                  </span>
                </TableCell>
                <TableCell className="whitespace-nowrap tabular-nums">
                  {text.dateTime(r.sealedAt)}
                </TableCell>
                <TableCell className="max-w-48 truncate text-neutral-fg2">
                  {approvers(r)}
                </TableCell>
                <TableCell className="text-right tabular-nums">
                  {r.majorCleared ?? 0}
                </TableCell>
                <TableCell className="text-right font-mono tabular-nums">
                  {r.seq}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </DataTableShell>
  );
}
