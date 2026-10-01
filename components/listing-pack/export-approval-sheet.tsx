"use client";

import { useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";

import { ClearanceDialog } from "@/components/approval/clearance-dialog";
import { OpenItemList, openItemKey } from "@/components/approval/open-item-list";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { approveByExport, getRunApproval } from "@/lib/actions/approval/approval.actions";
import { localizeError } from "@/lib/i18n/error-message";
import type { OpenItem } from "@/lib/types/approval";

import type { ExportApprovalOutcome, ExportSheetState } from "./export-approval";

/**
 * Action sheet of the export flow (009 FR-049, 010 FR-010, FR-013): open
 * MAJOR findings are confirmed with a reason and severity 2 results are
 * acknowledged, then the same download, ZIP or share action is retried and
 * recorded as the seller's approval.
 */
export function ExportApprovalSheet({
  runId,
  initial,
  onDone,
}: {
  runId: string;
  initial: ExportSheetState;
  onDone: (outcome: ExportApprovalOutcome) => void;
}) {
  const t = useTranslations("listingPack.approveSheet");
  const te = useTranslations("errors");
  const router = useRouter();
  const [view, setView] = useState(initial.view);
  const [acks, setAcks] = useState<Set<string>>(() => new Set());
  const [clearItem, setClearItem] = useState<OpenItem | null>(null);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  async function reload() {
    const next = await getRunApproval(runId);
    if (next.ok) setView(next.data);
  }

  function proceed() {
    setError(null);
    startTransition(async () => {
      const result = await approveByExport(runId, {
        method: initial.method,
        composedAssetIds: initial.ids,
        acknowledgeSafetyReview: [...acks],
      });
      if (result.ok) {
        router.refresh();
        onDone({ ok: true });
        return;
      }
      setError(result.error);
      const code = result.error.code;
      if (code === "APPROVAL_OPEN_ITEMS" || code === "APPROVAL_STALE" || code === "APPROVAL_CONFLICT") {
        await reload();
        return;
      }
      onDone({ ok: false, error: result.error });
    });
  }

  const approvalId = view.approvalId ?? null;
  const majorOpen = view.openItems.filter((item) => item.kind === "major_unconfirmed");
  const safetyPending = view.openItems.filter(
    (item) => item.kind === "safety_review" && item.composedAssetId && !acks.has(item.composedAssetId),
  );
  const canProceed = majorOpen.length === 0 && safetyPending.length === 0;

  return (
    <>
      <Dialog
        open={clearItem === null}
        onOpenChange={(open) => {
          if (!open && !pending) onDone({ ok: false, error: null, cancelled: true });
        }}
      >
        <DialogContent data-testid="export-approval-sheet">
          <DialogHeader>
            <DialogTitle>{t("title")}</DialogTitle>
            <DialogDescription>{t("body")}</DialogDescription>
          </DialogHeader>
          <OpenItemList
            items={view.openItems}
            assets={view.eligibleAssets}
            canConfirm={view.allowedActions.includes("confirm") && !!approvalId}
            acknowledged={acks}
            disabled={pending}
            onConfirm={setClearItem}
            onToggleAck={(id, checked) =>
              setAcks((current) => {
                const next = new Set(current);
                if (checked) next.add(id);
                else next.delete(id);
                return next;
              })
            }
          />
          {error ? <MessageBar intent="error">{localizeError(te, error)}</MessageBar> : null}
          <DialogFooter>
            <Button
              type="button"
              variant="outline"
              className="min-h-11"
              disabled={pending}
              onClick={() => onDone({ ok: false, error: null, cancelled: true })}
            >
              {t("cancel")}
            </Button>
            <Button
              type="button"
              className="min-h-11"
              disabled={!canProceed || pending}
              onClick={proceed}
              data-testid="export-approval-continue"
            >
              {pending ? t("working") : t(`continue.${initial.method}`)}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
      {approvalId ? (
        <ClearanceDialog
          key={clearItem ? openItemKey(clearItem) : "none"}
          approvalId={approvalId}
          item={clearItem}
          onOpenChange={(open) => {
            if (!open) setClearItem(null);
          }}
          onConfirmed={(updated) => {
            setError(null);
            setView(updated);
            setClearItem(null);
          }}
          onError={(failure) => {
            setError(failure);
            void reload();
          }}
        />
      ) : null}
    </>
  );
}
