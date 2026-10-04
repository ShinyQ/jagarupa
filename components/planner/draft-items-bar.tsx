"use client";

import { useState, useTransition } from "react";

import { CheckCircle2, ClipboardCheck } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { confirmPlan } from "@/lib/actions/planner/confirm-plan";
import { estimatePlan } from "@/lib/actions/planner/estimate-plan";
import { precheckPlan } from "@/lib/actions/planner/precheck-plan";
import { blocksConfirm } from "@/lib/planner/format";
import type { Plan, PlanEstimate } from "@/lib/types/planner";

import { ActionBar } from "./action-bar";
import { CoverageNote } from "./coverage-note";
import { usePlannerText } from "./use-planner-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** What the estimate was computed for: the draft items and their briefs. */
function draftSignature(plan: Plan): string {
  return JSON.stringify(
    plan.items
      .filter((item) => item.state === "draft")
      .map((item) => [item.itemId, item.brief, item.channels, item.confirmedMajorRuleIds ?? []]),
  );
}

/**
 * Confirm bar for draft items of an active plan (FR-043): items added later,
 * or edited items whose maximum credits rose, come back as `draft`. Pre-check
 * and estimate first, then confirm with the estimate key shown.
 */
export function DraftItemsBar({
  plan,
  onPlan,
  onError,
  canEdit,
}: {
  plan: Plan;
  onPlan: (plan: Plan) => void;
  onError: (error: ActionErrorPayload) => void;
  canEdit: boolean;
}) {
  const { t, root } = usePlannerText();
  const [checked, setChecked] = useState<{ signature: string; estimate: PlanEstimate } | null>(null);
  const [pending, startTransition] = useTransition();
  const drafts = plan.items.filter((item) => item.state === "draft");
  const signature = draftSignature(plan);
  const estimate = checked && checked.signature === signature ? checked.estimate : null;
  const estimates = new Map((estimate?.items ?? []).map((e) => [e.itemId, e]));
  const blocked = drafts.some((item) => blocksConfirm(item, estimates.get(item.itemId)));
  const draftCredits = drafts.reduce((sum, item) => sum + (estimates.get(item.itemId)?.maxCredits ?? 0), 0);

  function check() {
    startTransition(async () => {
      const prechecked = await precheckPlan(plan.planId, plan.etag);
      if (!prechecked.ok) {
        onError(prechecked.error);
        return;
      }
      onPlan(prechecked.data);
      const priced = await estimatePlan(plan.planId);
      if (!priced.ok) {
        onError(priced.error);
        return;
      }
      setChecked({ signature: draftSignature(prechecked.data), estimate: priced.data });
    });
  }

  function confirm() {
    if (!estimate) return;
    startTransition(async () => {
      const result = await confirmPlan(plan.planId, plan.etag, estimate.estimateKey);
      if (!result.ok) {
        onError(result.error);
        if (result.error.code === "PLAN_ESTIMATE_STALE") setChecked(null);
        return;
      }
      setChecked(null);
      onPlan(result.data);
    });
  }

  if (drafts.length === 0) return null;

  return (
    <ActionBar>
      <div className="flex min-w-0 flex-1 flex-col gap-2" role="status" aria-live="polite">
        <p className="text-body font-semibold text-neutral-fg1">{t("drafts.title", { count: drafts.length })}</p>
        {!estimate ? (
          <p className="text-caption text-neutral-fg3">{t("drafts.hint")}</p>
        ) : (
          <>
            <p className="text-caption text-neutral-fg2">
              {t("drafts.cost", { credits: root("common.credits", { count: draftCredits }) })}
              {estimate.perkiraan ? ` (${t("estimate.perkiraan")})` : ""}
            </p>
            <CoverageNote estimate={estimate} />
            {blocked ? (
              <p className="text-caption text-status-warning-fg">{t("review.blocked")}</p>
            ) : (
              <p className="flex items-center gap-1 text-caption text-neutral-fg1">
                <CheckCircle2 aria-hidden className="size-4 text-status-success-fg" strokeWidth={ICON_STROKE} />
                {t("review.ready")}
              </p>
            )}
          </>
        )}
      </div>
      {!estimate ? (
        <Button type="button" className="min-h-11" onClick={check} disabled={pending || !canEdit}>
          <ClipboardCheck aria-hidden />
          {pending ? t("review.checking") : t("drafts.check")}
        </Button>
      ) : (
        <Button
          type="button"
          size="lg"
          className="min-h-11 w-full sm:w-auto sm:min-w-44"
          onClick={confirm}
          disabled={pending || !canEdit || blocked}
        >
          {pending ? t("review.confirming") : t("drafts.confirm")}
        </Button>
      )}
    </ActionBar>
  );
}
