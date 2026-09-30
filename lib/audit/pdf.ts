/**
 * Browser rendering of an audit export (audit-export.v1) to PDF with jsPDF and
 * jspdf-autotable (FR-044, T050). The JSON export stays the authoritative
 * form; this prints the same content with every record hash. Import this
 * module dynamically so jsPDF stays out of the seller first-load bundle.
 */
import { jsPDF } from "jspdf";
import autoTable from "jspdf-autotable";

import type { AuditExport } from "@/lib/types/audit";

import { type AuditTable, type AuditViewContext, buildAuditSections, recordHeaderRows } from "./record-view";

export type AuditPdfLabels = AuditViewContext & {
  /** Resolves `disclaimerKey` or any other full message key. */
  message: (key: string) => string | null;
};

const MARGIN = 14;
const BRAND_RGB: [number, number, number] = [3, 126, 197];
const DANGER_RGB: [number, number, number] = [196, 49, 75];
const MONO = "courier";

type Doc = jsPDF & { lastAutoTable?: { finalY: number } };

function cursor(doc: Doc, fallback: number): number {
  return (doc.lastAutoTable?.finalY ?? fallback) + 6;
}

function ensureSpace(doc: Doc, y: number, needed: number): number {
  const pageHeight = doc.internal.pageSize.getHeight();
  if (y + needed > pageHeight - MARGIN) {
    doc.addPage();
    return MARGIN;
  }
  return y;
}

function heading(doc: Doc, text: string, y: number, size = 12): number {
  const top = ensureSpace(doc, y, 12);
  doc.setFont("helvetica", "bold");
  doc.setFontSize(size);
  doc.setTextColor(20, 20, 20);
  doc.text(text, MARGIN, top);
  doc.setFont("helvetica", "normal");
  return top + 3;
}

function keyValueTable(
  doc: Doc,
  rows: Array<{ label: string; value: string; mono?: boolean }>,
  startY: number,
): number {
  if (rows.length === 0) return startY;
  autoTable(doc, {
    startY,
    margin: { left: MARGIN, right: MARGIN },
    theme: "grid",
    styles: { font: "helvetica", fontSize: 8, cellPadding: 1.5, overflow: "linebreak", lineColor: 220 },
    columnStyles: { 0: { cellWidth: 50, fontStyle: "bold", textColor: 70 } },
    body: rows.map((r) => [r.label, r.value]),
    didParseCell: (data) => {
      if (data.section === "body" && data.column.index === 1 && rows[data.row.index]?.mono) {
        data.cell.styles.font = MONO;
      }
    },
  });
  return cursor(doc, startY);
}

function dataTable(doc: Doc, table: AuditTable, startY: number, emptyText: string): number {
  let y = startY;
  if (table.title) {
    y = ensureSpace(doc, y, 10);
    doc.setFont("helvetica", "bold");
    doc.setFontSize(9);
    doc.text(table.title, MARGIN, y);
    doc.setFont("helvetica", "normal");
    y += 2;
  }
  const mono = new Set(table.monoColumns ?? []);
  autoTable(doc, {
    startY: y,
    margin: { left: MARGIN, right: MARGIN },
    theme: "grid",
    styles: { font: "helvetica", fontSize: 7.5, cellPadding: 1.5, overflow: "linebreak", lineColor: 220 },
    headStyles: { fillColor: BRAND_RGB, textColor: 255, fontStyle: "bold" },
    head: [table.columns],
    body: table.rows.length ? table.rows : [[{ content: emptyText, colSpan: table.columns.length }]],
    didParseCell: (data) => {
      if (data.section === "body" && table.rows.length && mono.has(data.column.index)) {
        data.cell.styles.font = MONO;
      }
    },
  });
  return cursor(doc, y);
}

/** Renders the export into a jsPDF document (not saved). */
export function renderAuditPdf(exported: AuditExport, labels: AuditPdfLabels): jsPDF {
  const doc = new jsPDF({ unit: "mm", format: "a4" }) as Doc;
  const { t } = labels;
  const pageWidth = doc.internal.pageSize.getWidth();

  doc.setFont("helvetica", "bold");
  doc.setFontSize(16);
  doc.setTextColor(...BRAND_RGB);
  doc.text(t("export.pdfTitle"), MARGIN, 18);
  doc.setFont("helvetica", "normal");
  doc.setFontSize(9);
  doc.setTextColor(90, 90, 90);
  doc.text(t("export.generatedAt", { date: labels.dateTime(exported.generatedAt) }), MARGIN, 24);

  const chain = exported.chain;
  let y = 30;
  if (chain.status === "broken") {
    doc.setTextColor(...DANGER_RGB);
    doc.setFont("helvetica", "bold");
    const banner = t("chain.brokenBanner", {
      seq: chain.firstBreakSeq ?? "",
      kind: chain.breakKind ? t(`chain.kind.${chain.breakKind}`) : "",
    });
    const lines = doc.splitTextToSize(banner, pageWidth - MARGIN * 2) as string[];
    doc.text(lines, MARGIN, y);
    y += lines.length * 5 + 2;
    doc.setFont("helvetica", "normal");
  }
  doc.setTextColor(20, 20, 20);

  y = keyValueTable(
    doc,
    [
      { label: t("fields.approvalId"), value: exported.approvalId, mono: true },
      { label: t("fields.exportId"), value: exported.exportId, mono: true },
      { label: t("fields.generator"), value: exported.generator },
      { label: t("fields.chainStatus"), value: t(`chain.${chain.status}`) },
      { label: t("fields.chainMode"), value: t(`chain.mode.${chain.mode}`) },
      { label: t("fields.verifiedAt"), value: labels.dateTime(chain.verifiedAt) },
      { label: t("fields.headSeq"), value: String(chain.headSeq) },
      { label: t("chain.headHash"), value: chain.headHash, mono: true },
      ...(chain.entriesChecked !== undefined
        ? [{ label: t("fields.entriesChecked"), value: String(chain.entriesChecked) }]
        : []),
    ],
    y,
  );

  const disclaimer = (exported.disclaimerKey && labels.message(exported.disclaimerKey)) || t("export.disclaimer");
  doc.setFontSize(8);
  doc.setTextColor(90, 90, 90);
  const disclaimerLines = doc.splitTextToSize(disclaimer, pageWidth - MARGIN * 2) as string[];
  y = ensureSpace(doc, y, disclaimerLines.length * 4);
  doc.text(disclaimerLines, MARGIN, y);
  y += disclaimerLines.length * 4 + 2;

  exported.records.forEach((record, index) => {
    doc.addPage();
    y = heading(
      doc,
      t("export.recordHeading", {
        n: index + 1,
        total: exported.records.length,
        channel: labels.channelLabel(record.asset.channelId),
      }),
      MARGIN + 4,
      13,
    );
    y = keyValueTable(doc, recordHeaderRows(record, labels), y + 2);
    for (const section of buildAuditSections(record, labels)) {
      y = heading(doc, section.title, y + 2, 11);
      y = keyValueTable(doc, section.rows, y + 1);
      for (const table of section.tables) {
        y = dataTable(doc, table, y, t("values.none"));
      }
    }
  });

  const pages = doc.getNumberOfPages();
  for (let page = 1; page <= pages; page += 1) {
    doc.setPage(page);
    doc.setFontSize(7);
    doc.setTextColor(120, 120, 120);
    doc.setFont(MONO, "normal");
    doc.text(
      `${exported.approvalId}  ${t("export.page", { page, pages })}`,
      MARGIN,
      doc.internal.pageSize.getHeight() - 6,
    );
  }
  return doc;
}

/** Renders and downloads the PDF. */
export function downloadAuditPdf(exported: AuditExport, labels: AuditPdfLabels, fileName: string): void {
  renderAuditPdf(exported, labels).save(fileName);
}
