/**
 * Browser file exports shared by the dashboards (013 FR-041). CSV is native
 * (UTF-8 BOM, RFC 4180 quoting); Excel and PDF load their libraries on
 * demand so they never land in first-load JS.
 */

export type ExportValue = string | number | null | undefined;

export type ExportTable = {
  /** Section or sheet name. */
  name: string;
  headers: string[];
  rows: ExportValue[][];
};

export type PdfHeader = {
  title: string;
  /** Lines under the title (tenant, period, filters, generation time, estimate labels). */
  lines: string[];
};

const BOM = "\uFEFF";
const EXCEL_SHEET_NAME_MAX = 31;

function download(blob: Blob, fileName: string): void {
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = fileName;
  anchor.rel = "noopener";
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1_000);
}

/** RFC 4180 field: quote when it holds a quote, comma, CR or LF; double inner quotes. */
export function csvField(value: ExportValue): string {
  if (value === null || value === undefined) return "";
  const text = String(value);
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

function csvLine(values: ExportValue[]): string {
  return values.map(csvField).join(",");
}

/** Build CSV text: each table as a titled block, blocks separated by an empty line. */
export function toCsv(tables: ExportTable[], preamble: string[] = []): string {
  const lines: string[] = preamble.map((line) => csvLine([line]));
  if (preamble.length > 0) lines.push("");
  tables.forEach((table, index) => {
    if (index > 0) lines.push("");
    if (tables.length > 1) lines.push(csvLine([table.name]));
    lines.push(csvLine(table.headers));
    for (const row of table.rows) lines.push(csvLine(row));
  });
  return BOM + lines.join("\r\n") + "\r\n";
}

export function exportMultipleToCsv(
  tables: ExportTable[],
  fileBaseName: string,
  preamble: string[] = [],
): void {
  download(
    new Blob([toCsv(tables, preamble)], { type: "text/csv;charset=utf-8" }),
    `${fileBaseName}.csv`,
  );
}

function sheetNames(tables: ExportTable[]): string[] {
  const used = new Set<string>();
  return tables.map((table, index) => {
    const base =
      table.name.replace(/[\\/?*[\]:]/g, " ").trim().slice(0, EXCEL_SHEET_NAME_MAX) ||
      `Sheet${index + 1}`;
    let name = base;
    let n = 2;
    while (used.has(name.toLowerCase())) {
      const suffix = ` ${n++}`;
      name = base.slice(0, EXCEL_SHEET_NAME_MAX - suffix.length) + suffix;
    }
    used.add(name.toLowerCase());
    return name;
  });
}

/** One sheet per table, header row in bold. */
export async function exportMultipleToExcel(
  tables: ExportTable[],
  fileBaseName: string,
): Promise<void> {
  const { default: writeXlsxFile } = await import("write-excel-file/browser");
  const names = sheetNames(tables);
  const sheets = tables.map((table, index) => ({
    sheet: names[index],
    data: [
      table.headers.map((header) => ({ value: header, fontWeight: "bold" as const })),
      ...table.rows.map((row) =>
        row.map((value) =>
          value === null || value === undefined
            ? null
            : typeof value === "number"
              ? { value, type: Number }
              : { value: String(value), type: String },
        ),
      ),
    ],
  }));
  const blob = await writeXlsxFile(sheets).toBlob();
  download(blob, `${fileBaseName}.xlsx`);
}

/** Landscape A4 with a header block, then one titled table per section. */
export async function exportMultipleToPdf(
  tables: ExportTable[],
  fileBaseName: string,
  header: PdfHeader,
): Promise<void> {
  const [{ jsPDF }, { autoTable }] = await Promise.all([
    import("jspdf"),
    import("jspdf-autotable"),
  ]);
  const doc = new jsPDF({ orientation: "landscape", unit: "pt", format: "a4" });
  const margin = 40;
  let y = margin;

  doc.setFontSize(16);
  doc.text(header.title, margin, y);
  y += 20;
  doc.setFontSize(9);
  for (const line of header.lines) {
    const wrapped = doc.splitTextToSize(line, doc.internal.pageSize.getWidth() - margin * 2);
    doc.text(wrapped, margin, y);
    y += 12 * (Array.isArray(wrapped) ? wrapped.length : 1);
  }

  const lastY = () =>
    (doc as unknown as { lastAutoTable?: { finalY?: number } }).lastAutoTable
      ?.finalY ?? y;

  for (const table of tables) {
    y += 16;
    if (y > doc.internal.pageSize.getHeight() - margin * 2) {
      doc.addPage();
      y = margin;
    }
    doc.setFontSize(12);
    doc.text(table.name, margin, y);
    autoTable(doc, {
      startY: y + 6,
      margin: { left: margin, right: margin },
      head: [table.headers],
      body: table.rows.map((row) =>
        row.map((value) => (value === null || value === undefined ? "" : String(value))),
      ),
      styles: { fontSize: 8, cellPadding: 3 },
      headStyles: { fillColor: [3, 126, 197], textColor: 255 },
      theme: "grid",
    });
    y = lastY();
  }

  download(doc.output("blob"), `${fileBaseName}.pdf`);
}
