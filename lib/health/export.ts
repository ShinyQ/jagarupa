import type { ExportTable } from "@/lib/export-utils";
import type { ExportDataset, ExportFormat } from "@/lib/types/health";

/**
 * Adapter from the api ExportDataset to the browser exports (013 T084):
 * localized sheet names and headers, a PDF header with tenant name, period,
 * filters, generation time and the estimate labels. Cell values are the
 * api values as sent, so the file matches the screen.
 */

export type ExportContext = {
  /** Resolve an i18n key; falls back to the second key, then the key tail. */
  label: (key: string, fallbackKey?: string) => string;
  /** Resolve an i18n key or return null when it does not exist. */
  tryLabel: (key: string) => string | null;
  /** Localized header lines (tenant, period, filters, generated at). */
  headerLines: string[];
};

/** Cell values that are ids: shown with their label (the underlying value is unchanged). */
const VALUE_LABELS: Record<string, string> = {
  metricId: "health.metrics",
  item: "health.export.items",
  unit: "health.export.units",
  thresholdState: "health.export.thresholds",
};

function cellValue(
  key: string,
  value: string | number | null | undefined,
  tryLabel: ExportContext["tryLabel"],
) {
  const namespace = VALUE_LABELS[key];
  if (!namespace || typeof value !== "string") return value ?? null;
  return tryLabel(`${namespace}.${value}`) ?? value;
}

export function toExportTables(
  dataset: ExportDataset,
  label: ExportContext["label"],
  tryLabel: ExportContext["tryLabel"],
): ExportTable[] {
  return dataset.sheets.map((sheet) => ({
    name: label(`health.export.sheets.${sheet.sheetName}`),
    headers: sheet.headers.map((header) =>
      label(header.labelKey, `health.export.columns.${header.key}`),
    ),
    rows: sheet.rows.map((row) =>
      sheet.headers.map((header) =>
        cellValue(header.key, row[header.key], tryLabel),
      ),
    ),
  }));
}

export async function downloadHealthExport(
  dataset: ExportDataset,
  format: ExportFormat,
  context: ExportContext,
): Promise<void> {
  const utils = await import("@/lib/export-utils");
  const tables = toExportTables(dataset, context.label, context.tryLabel);
  const title = context.label(dataset.titleKey, "health.export.title.tenant");
  const labels = dataset.labels.map((key) => context.label(key));
  const lines = [...context.headerLines, ...labels];
  if (format === "csv") {
    utils.exportMultipleToCsv(tables, dataset.fileBaseName, [title, ...lines]);
  } else if (format === "xlsx") {
    const info: ExportTable = {
      name: context.label("health.export.sheets.info"),
      headers: [title],
      rows: lines.map((line) => [line]),
    };
    await utils.exportMultipleToExcel([info, ...tables], dataset.fileBaseName);
  } else {
    await utils.exportMultipleToPdf(tables, dataset.fileBaseName, {
      title,
      lines,
    });
  }
}
