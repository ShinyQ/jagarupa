"use client";

import { useState, useTransition } from "react";

import { useTranslations } from "next-intl";

import { ChevronDown, Download } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { getHealthExportDataset } from "@/lib/actions/health/get-export-dataset";
import { getOpsHealthExportDataset } from "@/lib/actions/ops-health/get-export-dataset";
import { useHealthLabels } from "@/lib/hooks/use-health-labels";
import { formatDateTime } from "@/lib/i18n/format";
import {
  EXPORT_FORMATS,
  type ExportFormat,
  type HealthFilters,
  type OpsFilters,
} from "@/lib/types/health";

type Props =
  | { scope: "tenant"; filters: HealthFilters; headerLines: string[] }
  | { scope: "platform"; filters: OpsFilters; headerLines: string[] };

/**
 * Export the current filtered view as CSV, Excel or PDF (FR-041). The api
 * returns the sheet data and writes the audit entry; the file is built in the
 * browser with libraries loaded only on click.
 */
export function ExportMenu(props: Props) {
  const { t, locale, keyLabel, tryLabel } = useHealthLabels();
  const te = useTranslations("errors");
  const [pending, startTransition] = useTransition();
  const [error, setError] = useState<string | null>(null);

  function run(format: ExportFormat) {
    setError(null);
    startTransition(async () => {
      const result =
        props.scope === "tenant"
          ? await getHealthExportDataset(format, props.filters)
          : await getOpsHealthExportDataset(format, props.filters);
      if (!result.ok) {
        const code = result.error.code;
        setError(te.has(code) ? te(code) : te("INTERNAL_ERROR"));
        return;
      }
      try {
        const { downloadHealthExport } = await import("@/lib/health/export");
        await downloadHealthExport(result.data, format, {
          label: keyLabel,
          tryLabel,
          headerLines: [
            ...props.headerLines,
            t("health.export.generatedAt", {
              time: formatDateTime(result.data.generatedAt || new Date(), locale),
            }),
          ],
        });
      } catch {
        setError(t("health.export.failed"));
      }
    });
  }

  return (
    <div className="flex flex-col items-end gap-1">
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button
            type="button"
            variant="outline"
            className="min-h-11"
            disabled={pending}
            aria-busy={pending || undefined}
          >
            <Download aria-hidden />
            {pending ? t("health.export.preparing") : t("health.export.button")}
            <ChevronDown aria-hidden className="text-neutral-fg3" />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end">
          {EXPORT_FORMATS.map((format) => (
            <DropdownMenuItem
              key={format}
              className="min-h-11"
              onSelect={() => run(format)}
            >
              {t(`health.export.format.${format}`)}
            </DropdownMenuItem>
          ))}
        </DropdownMenuContent>
      </DropdownMenu>
      {error ? (
        <p role="alert" className="text-caption text-status-danger-fg">
          {error}
        </p>
      ) : null}
    </div>
  );
}
