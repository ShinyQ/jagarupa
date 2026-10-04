"use client";

import { useCallback, useEffect, useRef, useState, useTransition } from "react";

import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";

import { CheckCircle2, RefreshCw, Trash2 } from "lucide-react";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { confirmPlan } from "@/lib/actions/planner/confirm-plan";
import { deletePlan } from "@/lib/actions/planner/delete-plan";
import { estimatePlan } from "@/lib/actions/planner/estimate-plan";
import { getPlan } from "@/lib/actions/planner/get-plan";
import { editPlanItem, patchPlan } from "@/lib/actions/planner/patch-plan";
import { precheckPlan } from "@/lib/actions/planner/precheck-plan";
import { PLANNER_HREF } from "@/lib/nav/seller-menu";
import { plannerPlanHref } from "@/lib/planner/routes";
import { blocksConfirm } from "@/lib/planner/format";
import type { ChannelOption, PresetOption, ProductOption } from "@/lib/types/campaign";
import type { ImageEngineList } from "@/lib/types/images";
import type { Plan, PlanEstimate, PlanItem } from "@/lib/types/planner";

import { ActionBar } from "./action-bar";
import { EstimateSummary } from "./estimate-summary";
import { PlanItems } from "./plan-items";
import { StaleNotice } from "./stale-notice";
import { usePlannerText } from "./use-planner-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

// Heavy parts load on demand to keep the seller first-load JS budget (FR-032).
const ItemBriefSheet = dynamic(() => import("./item-brief-sheet").then((m) => m.ItemBriefSheet));
const SeriesLookCard = dynamic(() => import("./series-look-card").then((m) => m.SeriesLookCard));
const ConfirmDialog = dynamic(() => import("./cancel-dialog").then((m) => m.ConfirmDialog));
const SeriesLookEditor = dynamic(() => import("./series-look-editor").then((m) => m.SeriesLookEditor));

const ITEM_ISSUE_CODES = new Set(["PLAN_PRECHECK_BLOCKED", "PLAN_MAJOR_UNCONFIRMED", "PLAN_ITEMS_NOT_READY"]);

function itemIdsOf(error: ActionErrorPayload): string[] {
  const ids = error.details?.itemIds;
  return Array.isArray(ids) ? ids.filter((id): id is string => typeof id === "string") : [];
}

/**
 * Review and confirm a draft plan (US2, T043, T044): pre-check and estimate
 * run on open and after every edit; confirm sends the estimate key the seller
 * saw. Per-item issues show inline with their fix.
 */
export function PlanReview({
  initialPlan,
  products,
  thumbs,
  customNames,
  channels,
  presets,
  canEdit,
  productOptions = [],
  engineCatalog = null,
  today,
}: {
  initialPlan: Plan;
  products: Record<string, string>;
  thumbs?: Record<string, string | null>;
  customNames?: Record<string, string>;
  channels: ChannelOption[];
  presets: PresetOption[];
  canEdit: boolean;
  productOptions?: ProductOption[];
  engineCatalog?: ImageEngineList | null;
  today?: string;
}) {
  const { t, error: errorText } = usePlannerText();
  const router = useRouter();
  const [plan, setPlan] = useState(initialPlan);
  const [estimate, setEstimate] = useState<PlanEstimate | null>(null);
  const [checking, setChecking] = useState(true);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [stale, setStale] = useState(false);
  const [highlighted, setHighlighted] = useState<Set<string>>(new Set());
  const [editing, setEditing] = useState<PlanItem | null>(null);
  const [busyItem, setBusyItem] = useState<string | null>(null);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [lookEditor, setLookEditor] = useState<null | "look" | "engine">(null);
  const [pending, startTransition] = useTransition();

  const handleError = useCallback((payload: ActionErrorPayload) => {
    if (payload.code === "PLAN_STALE") {
      setStale(true);
      return;
    }
    if (ITEM_ISSUE_CODES.has(payload.code)) setHighlighted(new Set(itemIdsOf(payload)));
    setError(payload);
  }, []);

  /** Pre-check (changes the etag and findings), then price the plan. */
  const refresh = useCallback(
    async (base: Plan) => {
      setChecking(true);
      setError(null);
      let current = base;
      if (canEdit) {
        const checked = await precheckPlan(base.planId, base.etag);
        if (checked.ok) {
          current = checked.data;
          setPlan(current);
        } else {
          handleError(checked.error);
        }
      }
      const priced = await estimatePlan(current.planId);
      if (priced.ok) setEstimate(priced.data);
      else handleError(priced.error);
      setChecking(false);
    },
    [canEdit, handleError],
  );

  // Pre-check and estimate once per plan: later updates come from the actions' results.
  const checkedPlanId = useRef<string | null>(null);
  useEffect(() => {
    if (checkedPlanId.current === initialPlan.planId) return;
    checkedPlanId.current = initialPlan.planId;
    void refresh(initialPlan);
  }, [initialPlan, refresh]);

  function reload() {
    startTransition(async () => {
      const fresh = await getPlan(plan.planId);
      if (!fresh.ok) {
        handleError(fresh.error);
        return;
      }
      setStale(false);
      setHighlighted(new Set());
      setPlan(fresh.data);
      await refresh(fresh.data);
    });
  }

  function afterEdit(next: Plan) {
    setPlan(next);
    setHighlighted(new Set());
    void refresh(next);
  }

  function removeItem(item: PlanItem) {
    setBusyItem(item.itemId);
    startTransition(async () => {
      const result = await patchPlan(plan.planId, plan.etag, { removeItemIds: [item.itemId] });
      setBusyItem(null);
      if (!result.ok) handleError(result.error);
      else afterEdit(result.data);
    });
  }

  function confirmRule(item: PlanItem, ruleId: string, checked: boolean) {
    const current = item.confirmedMajorRuleIds ?? [];
    const next = checked ? [...new Set([...current, ruleId])] : current.filter((id) => id !== ruleId);
    setBusyItem(item.itemId);
    startTransition(async () => {
      const result = await editPlanItem(plan.planId, plan.etag, item.itemId, {
        confirmedMajorRuleIds: next,
      });
      setBusyItem(null);
      if (!result.ok) {
        handleError(result.error);
        return;
      }
      // A confirmation does not change prices: keep the estimate, no re-check needed.
      setPlan(result.data);
    });
  }

  function confirm() {
    if (!estimate) return;
    setError(null);
    startTransition(async () => {
      const result = await confirmPlan(plan.planId, plan.etag, estimate.estimateKey);
      if (!result.ok) {
        handleError(result.error);
        if (result.error.code === "PLAN_ESTIMATE_STALE") {
          const priced = await estimatePlan(plan.planId);
          if (priced.ok) setEstimate(priced.data);
        }
        return;
      }
      router.push(plannerPlanHref(result.data.planId));
      router.refresh();
    });
  }

  function discard() {
    startTransition(async () => {
      const result = await deletePlan(plan.planId, plan.etag);
      if (!result.ok) {
        handleError(result.error);
        return;
      }
      router.push(PLANNER_HREF);
    });
  }

  const live = plan.items.filter((item) => item.state !== "cancelled");
  const estimates = new Map((estimate?.items ?? []).map((e) => [e.itemId, e]));
  // FR-016, FR-017: G1 or BLOCKER, unconfirmed MAJOR or an unpriced item keeps confirm off.
  const blocked = live.some((item) => blocksConfirm(item, estimates.get(item.itemId)));
  const disabled = pending || checking || stale || !estimate || !canEdit || blocked;
  const editingName = editing ? (products[editing.productSkuClusterId] ?? t("item.unknownProduct")) : "";

  return (
    <div className="flex flex-col gap-5">
      {stale ? <StaleNotice onReload={reload} pending={pending} /> : null}
      {!canEdit ? <MessageBar intent="info">{t("review.noPermission")}</MessageBar> : null}

      <EstimateSummary estimate={estimate} loading={checking && !estimate} />

      <SeriesLookCard
        presets={presets}
        value={{ presetId: plan.seriesLook.presetId, useStorePhotos: plan.seriesLook.useStorePhotos }}
        engine={plan.seriesLook.imageEngine}
        look={plan.seriesLook}
        onEdit={canEdit ? () => setLookEditor("look") : undefined}
        disabled={pending || stale}
      />

      <section aria-labelledby="review-items" className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="review-items" className="text-title3 text-neutral-fg1">
            {t("review.itemsHeading", { count: live.length })}
          </h2>
          <Button
            type="button"
            variant="outline"
            className="min-h-11"
            onClick={() => void refresh(plan)}
            disabled={pending || checking || stale}
          >
            <RefreshCw aria-hidden />
            {checking ? t("review.checking") : t("review.recheck")}
          </Button>
        </div>
        <PlanItems
          items={plan.items}
          planId={plan.planId}
          planState={plan.state}
          products={products}
          thumbs={thumbs}
          customNames={customNames}
          estimate={estimate}
          busyItemId={pending && !busyItem ? "*" : busyItem}
          highlighted={highlighted}
          onEdit={canEdit ? setEditing : undefined}
          onRemove={canEdit && live.length > 1 ? removeItem : undefined}
          onConfirmRule={canEdit ? confirmRule : undefined}
          onFixEngine={canEdit ? () => setLookEditor("engine") : undefined}
          today={today}
        />
      </section>

      {error ? <MessageBar intent="error">{errorText(error)}</MessageBar> : null}

      <ActionBar>
        <div className="min-w-0 flex-1" role="status" aria-live="polite">
          {checking ? (
            <p className="text-body text-neutral-fg2">{t("review.checking")}</p>
          ) : blocked ? (
            <p className="text-body text-status-warning-fg">{t("review.blocked")}</p>
          ) : (
            <p className="flex items-center gap-1.5 text-body text-neutral-fg1">
              <CheckCircle2 aria-hidden strokeWidth={ICON_STROKE} className="size-4 text-status-success-fg" />
              {t("review.ready")}
            </p>
          )}
          <p className="text-caption text-neutral-fg3">{t("review.confirmHint")}</p>
        </div>
        {canEdit ? (
          <Button
            type="button"
            variant="subtle"
            className="min-h-11"
            disabled={pending}
            onClick={() => setConfirmDelete(true)}
          >
            <Trash2 aria-hidden />
            {t("review.deleteDraft")}
          </Button>
        ) : null}
        <Button
          type="button"
          size="lg"
          className="min-h-11 w-full sm:w-auto sm:min-w-44"
          onClick={confirm}
          disabled={disabled}
        >
          {pending && !busyItem ? t("review.confirming") : t("review.confirm")}
        </Button>
      </ActionBar>

      {editing ? (
        <ItemBriefSheet
          planId={plan.planId}
          etag={plan.etag}
          item={editing}
          product={productOptions.find((p) => p.skuClusterId === editing.productSkuClusterId) ?? null}
          productName={editingName}
          channels={channels}
          onOpenChange={(open) => {
            if (!open) setEditing(null);
          }}
          onSaved={afterEdit}
        />
      ) : null}
      {lookEditor ? (
        <SeriesLookEditor
          plan={plan}
          presets={presets}
          engineCatalog={engineCatalog}
          focus={lookEditor === "engine" ? "engine" : null}
          onOpenChange={(open) => {
            if (!open) setLookEditor(null);
          }}
          onSaved={afterEdit}
        />
      ) : null}
      {confirmDelete ? (
        <ConfirmDialog
          open
          onOpenChange={setConfirmDelete}
          onConfirm={discard}
          title={t("review.deleteTitle")}
          body={t("review.deleteBody")}
          confirmLabel={t("review.deleteConfirm")}
        />
      ) : null}
    </div>
  );
}
