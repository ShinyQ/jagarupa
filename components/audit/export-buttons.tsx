"use client";

import { useState, useTransition } from "react";

import { useTranslations } from "next-intl";

import { FileJson, FileText } from "lucide-react";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { exportAudit } from "@/lib/actions/audit/audit.actions";
import { localizeError } from "@/lib/i18n/error-message";
import type { AuditExportFormat } from "@/lib/types/audit";

import { useAuditText } from "./use-audit-text";

function downloadBlob(blob: Blob, fileName: string) {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = fileName;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1_000);
}

/**
 * "Unduh JSON" (authoritative, audit-export.v1) and "Unduh PDF" (rendered in
 * the browser from the same JSON, FR-044). Every export is audited by the api.
 */
export function ExportButtons({ approvalId }: { approvalId: string }) {
  const t = useTranslations("audit.export");
  const te = useTranslations("errors");
  const labels = useAuditText();
  const [busy, setBusy] = useState<AuditExportFormat | null>(null);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [failed, setFailed] = useState(false);
  const [, startTransition] = useTransition();

  function run(format: AuditExportFormat) {
    setError(null);
    setFailed(false);
    setBusy(format);
    startTransition(async () => {
      try {
        const result = await exportAudit(approvalId, format, labels.locale);
        if (!result.ok) {
          setError(result.error);
          return;
        }
        const base = `jagarupa-audit-${approvalId}`;
        if (format === "json") {
          downloadBlob(
            new Blob([JSON.stringify(result.data, null, 2)], { type: "application/json" }),
            `${base}.json`,
          );
        } else {
          const { downloadAuditPdf } = await import("@/lib/audit/pdf");
          downloadAuditPdf(result.data, labels, `${base}.pdf`);
        }
      } catch {
        setFailed(true);
      } finally {
        setBusy(null);
      }
    });
  }

  return (
    <div className="flex flex-col gap-2">
      <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
        <Button
          type="button"
          variant="outline"
          className="min-h-11"
          disabled={busy !== null}
          onClick={() => run("json")}
          data-testid="audit-export-json"
        >
          <FileJson aria-hidden />
          {busy === "json" ? t("exporting") : t("json")}
        </Button>
        <Button
          type="button"
          variant="outline"
          className="min-h-11"
          disabled={busy !== null}
          onClick={() => run("pdf")}
          data-testid="audit-export-pdf"
        >
          <FileText aria-hidden />
          {busy === "pdf" ? t("exporting") : t("pdf")}
        </Button>
      </div>
      <p className="text-caption text-neutral-fg3">{t("disclaimer")}</p>
      {error ? <MessageBar intent="error">{localizeError(te, error)}</MessageBar> : null}
      {failed ? <MessageBar intent="error">{t("failed")}</MessageBar> : null}
    </div>
  );
}
