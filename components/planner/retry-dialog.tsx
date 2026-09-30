"use client";

import { useEffect, useState } from "react";

import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { estimatePlan } from "@/lib/actions/planner/estimate-plan";
import { formatRupiah } from "@/lib/planner/format";
import type { PlanEstimate, PlanItem } from "@/lib/types/planner";

import { usePlannerText } from "./use-planner-text";

/**
 * "Buat ulang" (FR-036, US4): the fresh item estimate comes first; retry
 * only sends the `estimateKey` of the estimate shown here.
 */
export function RetryDialog({
  planId,
  item,
  name,
  onOpenChange,
  onConfirm,
  pending,
}: {
  planId: string;
  item: PlanItem | null;
  name: string;
  onOpenChange: (open: boolean) => void;
  onConfirm: (item: PlanItem, estimateKey: string) => void;
  pending: boolean;
}) {
  const { t, root, error: errorText } = usePlannerText();
  const [estimate, setEstimate] = useState<PlanEstimate | null>(null);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const itemId = item?.itemId ?? null;

  useEffect(() => {
    if (!itemId) return;
    let cancelled = false;
    void estimatePlan(planId).then((result) => {
      if (cancelled) return;
      if (result.ok) {
        setEstimate(result.data);
        setError(null);
      } else {
        setEstimate(null);
        setError(result.error);
      }
    });
    return () => {
      cancelled = true;
      setEstimate(null);
      setError(null);
    };
  }, [planId, itemId]);

  const priced = estimate?.items.find((i) => i.itemId === itemId) ?? null;
  const ready = !!estimate && !!priced && !priced.unavailableReason;

  return (
    <AlertDialog open={item !== null} onOpenChange={onOpenChange}>
      <AlertDialogContent>
        <AlertDialogHeader>
          <AlertDialogTitle>{t("item.retryTitle")}</AlertDialogTitle>
          <AlertDialogDescription>
            {name} {t("item.retryBody")}
          </AlertDialogDescription>
        </AlertDialogHeader>
        <div className="flex flex-col gap-2 rounded-md border border-neutral-stroke2 bg-neutral-bg2 p-3" role="status" aria-live="polite">
          {error ? (
            <MessageBar intent="error">{errorText(error)}</MessageBar>
          ) : !estimate ? (
            <p className="text-body text-neutral-fg2">{t("item.retryLoading")}</p>
          ) : !priced || priced.unavailableReason ? (
            <p className="text-body text-status-warning-fg">{t("estimate.unavailable")}</p>
          ) : (
            <>
              <p className="flex flex-wrap items-center gap-2 text-body text-neutral-fg1">
                <span className="text-subtitle font-semibold tabular-nums">
                  {root("common.credits", { count: priced.maxCredits })}
                </span>
                {estimate.perkiraan ? (
                  <Badge appearance="tint" color="warning">
                    {t("estimate.perkiraan")}
                  </Badge>
                ) : null}
              </p>
              <p className="text-caption text-neutral-fg2">
                {t("estimate.itemTypical", { idr: formatRupiah(priced.typicalIdr) })}
              </p>
              {!priced.covered ? (
                <p className="text-caption text-status-warning-fg">{t("estimate.notCovered")}</p>
              ) : null}
            </>
          )}
        </div>
        <AlertDialogFooter>
          <AlertDialogCancel className="min-h-11">{t("common.keep")}</AlertDialogCancel>
          <Button
            type="button"
            className="min-h-11"
            disabled={!ready || pending}
            onClick={() => {
              if (item && estimate) onConfirm(item, estimate.estimateKey);
            }}
          >
            {t("item.retryConfirm")}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
}
