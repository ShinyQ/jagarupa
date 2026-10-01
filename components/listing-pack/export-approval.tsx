"use client";

import { createContext, type ReactNode, useCallback, useContext, useRef, useState } from "react";

import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";

import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { approveByExport, getRunApproval } from "@/lib/actions/approval/approval.actions";
import type { ApprovalRequest, ExportMethod } from "@/lib/types/approval";
import type { ApprovalStatus } from "@/lib/types/listing-pack";

const ExportApprovalSheet = dynamic(() =>
  import("./export-approval-sheet").then((m) => m.ExportApprovalSheet),
);

export type ExportApprovalOutcome =
  | { ok: true }
  | { ok: false; error: ActionErrorPayload | null; cancelled?: boolean };

type EnsureApproved = (method: ExportMethod, composedAssetIds: string[]) => Promise<ExportApprovalOutcome>;

const ExportApprovalContext = createContext<EnsureApproved>(async () => ({ ok: true }));

/**
 * Records the seller's approval before a download, ZIP or share delivers
 * files (010 FR-057, 009 FR-049; user, 2026-09-30: no separate approve step).
 * Resolves `ok` once the request is approved; cancelled when the seller
 * closes the action sheet.
 */
export function useExportApproval(): EnsureApproved {
  return useContext(ExportApprovalContext);
}

export type ExportSheetState = { method: ExportMethod; ids: string[]; view: ApprovalRequest };

/**
 * Wraps the listing pack: the export actions call `ensureApproved` first. On
 * open items the action sheet (loaded on demand) asks for the 008 MAJOR
 * confirmation and the severity 2 acknowledgement, then retries the action.
 */
export function ExportApprovalProvider({
  runId,
  approval,
  children,
}: {
  runId: string;
  approval: ApprovalStatus;
  children: ReactNode;
}) {
  const router = useRouter();
  const [sheet, setSheet] = useState<ExportSheetState | null>(null);
  const resolver = useRef<((outcome: ExportApprovalOutcome) => void) | null>(null);

  const finish = useCallback((outcome: ExportApprovalOutcome) => {
    resolver.current?.(outcome);
    resolver.current = null;
    setSheet(null);
  }, []);

  const ensureApproved = useCallback<EnsureApproved>(
    async (method, composedAssetIds) => {
      if (approval === "approved") return { ok: true };
      const result = await approveByExport(runId, { method, composedAssetIds });
      if (result.ok) {
        if (result.data.recorded) router.refresh();
        return { ok: true };
      }
      if (result.error.code !== "APPROVAL_OPEN_ITEMS") return { ok: false, error: result.error };
      const view = await getRunApproval(runId);
      if (!view.ok) return { ok: false, error: view.error };
      return new Promise<ExportApprovalOutcome>((resolve) => {
        resolver.current?.({ ok: false, error: null, cancelled: true });
        resolver.current = resolve;
        setSheet({ method, ids: composedAssetIds, view: view.data });
      });
    },
    [approval, router, runId],
  );

  return (
    <ExportApprovalContext.Provider value={ensureApproved}>
      {children}
      {sheet ? <ExportApprovalSheet runId={runId} initial={sheet} onDone={finish} /> : null}
    </ExportApprovalContext.Provider>
  );
}
