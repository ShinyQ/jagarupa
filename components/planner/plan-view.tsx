"use client";

import { useCallback, useEffect, useRef, useState, useTransition } from "react";

import dynamic from "next/dynamic";

import { CircleStop, Hourglass, Pencil, Plus, Wallet } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { cancelPlanItem } from "@/lib/actions/planner/cancel-item";
import { cancelPlan } from "@/lib/actions/planner/cancel-plan";
import { getPlan } from "@/lib/actions/planner/get-plan";
import { patchPlan } from "@/lib/actions/planner/patch-plan";
import { retryPlanItem } from "@/lib/actions/planner/retry-item";
import { startPlanItemNow } from "@/lib/actions/planner/start-item-now";
import { formatPlanDateTime, formatRupiah, isPlanLive } from "@/lib/planner/format";
import type { ChannelOption, PresetOption, ProductOption } from "@/lib/types/campaign";
import type { ImageEngineList } from "@/lib/types/images";
import { type Plan, type PlanItem, type PlannerTimeZone, PLANNER_LIMITS } from "@/lib/types/planner";

import { DraftItemsBar } from "./draft-items-bar";
import { PlanItems } from "./plan-items";
import { PlanNotices } from "./plan-notices";
import { PlanProgress } from "./plan-progress";
import { ReviewNav } from "./review-nav";
import { StaleNotice } from "./stale-notice";
import { usePlannerText } from "./use-planner-text";

// Heavy parts load on demand to keep the seller first-load JS budget (FR-032).
const LiveItemPanel = dynamic(() => import("./live-item-panel").then((m) => m.LiveItemPanel));
const SeriesCheckCard = dynamic(() => import("./series-check-card").then((m) => m.SeriesCheckCard));
const SeriesLookCard = dynamic(() => import("./series-look-card").then((m) => m.SeriesLookCard));
const SeriesLookEditor = dynamic(() => import("./series-look-editor").then((m) => m.SeriesLookEditor));
const ItemBriefSheet = dynamic(() => import("./item-brief-sheet").then((m) => m.ItemBriefSheet));
const PlanAddSheet = dynamic(() => import("./plan-add-sheet").then((m) => m.PlanAddSheet));
const RetryDialog = dynamic(() => import("./retry-dialog").then((m) => m.RetryDialog));
const ItemCancelDialog = dynamic(() => import("./cancel-dialog").then((m) => m.ItemCancelDialog));
const PlanCancelDialog = dynamic(() => import("./cancel-dialog").then((m) => m.PlanCancelDialog));

const REFRESH_MS = 15_000;
/** After a cancel, keep polling until started items settle (FR-045, SC-007), at most 3 minutes. */
const SETTLE_MS = 3 * 60_000;
const STARTED = new Set(["queued", "running"]);

type Result = { ok: true; data: Plan } | { ok: false; error: ActionErrorPayload };

function totalsKey(plan: Plan): string {
  const totals = plan.totals;
  return totals ? `${totals.creditsSettled}:${totals.creditsRefunded}:${totals.idrActual}` : "";
}

function PlanName({
  plan,
  canEdit,
  onSaved,
  onError,
}: {
  plan: Plan;
  canEdit: boolean;
  onSaved: (plan: Plan) => void;
  onError: (error: ActionErrorPayload) => void;
}) {
  const { t } = usePlannerText();
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState(plan.name);
  const [pending, startTransition] = useTransition();

  if (!editing) {
    return canEdit ? (
      <Button
        type="button"
        variant="subtle"
        className="min-h-11 self-start"
        onClick={() => {
          setName(plan.name);
          setEditing(true);
        }}
      >
        <Pencil aria-hidden />
        {t("detail.rename")}
      </Button>
    ) : null;
  }
  return (
    <form
      className="flex flex-wrap items-center gap-2"
      onSubmit={(e) => {
        e.preventDefault();
        startTransition(async () => {
          const result = await patchPlan(plan.planId, plan.etag, { name });
          if (!result.ok) {
            onError(result.error);
            return;
          }
          onSaved(result.data);
          setEditing(false);
        });
      }}
    >
      <label htmlFor="plan-name" className="sr-only">
        {t("detail.nameLabel")}
      </label>
      <Input
        id="plan-name"
        className="min-h-11 max-w-sm"
        value={name}
        maxLength={PLANNER_LIMITS.maxPlanNameLength}
        onChange={(e) => setName(e.target.value)}
        disabled={pending}
      />
      <Button type="submit" className="min-h-11" disabled={pending || !name.trim()}>
        {pending ? t("common.saving") : t("common.save")}
      </Button>
      <Button type="button" variant="outline" className="min-h-11" onClick={() => setEditing(false)} disabled={pending}>
        {t("common.cancel")}
      </Button>
    </form>
  );
}

/**
 * Plan progress and edits (US3 to US6, FR-043, T049, T050, T066): totals,
 * items grouped by moment with their actions, edits of unstarted items, new
 * moments or products (confirmed through the draft bar), series look, live
 * item, series check and plan cancel. Refreshes every 15 s while active, and
 * after a cancel until refunds settle.
 */
export function PlanView({
  initialPlan,
  products,
  thumbs,
  customNames,
  presets,
  canStart,
  canCancel,
  timeZone,
  channels = [],
  productOptions = [],
  engineCatalog = null,
  today,
}: {
  initialPlan: Plan;
  products: Record<string, string>;
  thumbs?: Record<string, string | null>;
  customNames?: Record<string, string>;
  presets: PresetOption[];
  canStart: boolean;
  canCancel: boolean;
  timeZone?: PlannerTimeZone;
  channels?: ChannelOption[];
  productOptions?: ProductOption[];
  engineCatalog?: ImageEngineList | null;
  today?: string;
}) {
  const { t, locale, error: errorText } = usePlannerText();
  const [plan, setPlan] = useState(initialPlan);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [stale, setStale] = useState(false);
  const [busyItem, setBusyItem] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState<PlanItem | null>(null);
  const [retrying, setRetrying] = useState<PlanItem | null>(null);
  const [editing, setEditing] = useState<PlanItem | null>(null);
  const [adding, setAdding] = useState(false);
  const [lookEditor, setLookEditor] = useState<null | "look" | "engine">(null);
  const [confirmCancel, setConfirmCancel] = useState(false);
  const [settleUntil, setSettleUntil] = useState<number | null>(null);
  const lastTotals = useRef<string>("");
  const [pending, startTransition] = useTransition();

  const active = plan.state === "active";
  const live = active && isPlanLive(plan.items);
  const settling = settleUntil !== null;
  const editable = active && canStart;

  const reload = useCallback(async () => {
    const fresh = await getPlan(initialPlan.planId);
    if (fresh.ok) {
      setPlan(fresh.data);
      setStale(false);
    }
    return fresh;
  }, [initialPlan.planId]);

  useEffect(() => {
    if (!live && !settling) return;
    const timer = window.setInterval(() => {
      if (document.visibilityState === "visible" || settling) void reload();
    }, REFRESH_MS);
    return () => window.clearInterval(timer);
  }, [live, settling, reload]);

  // Stop the post-cancel polling once no item is started and the totals stopped moving.
  useEffect(() => {
    if (settleUntil === null) return;
    const key = totalsKey(plan);
    const started = plan.items.some((item) => STARTED.has(item.state));
    const done = (!started && key === lastTotals.current) || Date.now() > settleUntil;
    lastTotals.current = key;
    if (done) {
      const timer = window.setTimeout(() => setSettleUntil(null), 0);
      return () => window.clearTimeout(timer);
    }
  }, [plan, settleUntil]);

  function handle(result: Result) {
    if (result.ok) {
      setPlan(result.data);
      setError(null);
      return;
    }
    handleError(result.error);
  }

  function handleError(payload: ActionErrorPayload) {
    if (payload.code === "PLAN_STALE") setStale(true);
    else setError(payload);
  }

  function itemAction(item: PlanItem, run: () => Promise<Result>) {
    setBusyItem(item.itemId);
    startTransition(async () => {
      handle(await run());
      setBusyItem(null);
    });
  }

  const nameOf = (item: PlanItem | null) =>
    item ? (products[item.productSkuClusterId] ?? t("item.unknownProduct")) : "";

  const hasReady = plan.items.some((item) => item.state === "ready" && item.latestRunId);
  const liveItems = plan.items.filter((item) => item.state !== "cancelled");
  const totals = plan.totals;
  const cancelled = plan.state === "cancelled";

  return (
    <div className="flex flex-col gap-5">
      {stale ? (
        <StaleNotice
          pending={pending}
          onReload={() =>
            startTransition(async () => {
              await reload();
            })
          }
        />
      ) : null}
      {error ? <MessageBar intent="error">{errorText(error)}</MessageBar> : null}

      <div className="flex flex-col gap-1">
        <p className="text-caption text-neutral-fg3">
          {plan.confirmedAt ? t("detail.confirmedAt", { date: formatPlanDateTime(plan.confirmedAt, locale, timeZone) }) : null}
          {plan.cancelledAt
            ? ` ${t("detail.cancelledAt", { date: formatPlanDateTime(plan.cancelledAt, locale, timeZone) })}`
            : null}
        </p>
        <PlanName plan={plan} canEdit={editable} onSaved={setPlan} onError={handleError} />
      </div>

      {cancelled && totals ? (
        <MessageBar intent={settling ? "info" : "success"} icon={settling ? <Hourglass /> : <Wallet />} layout="multiline">
          {settling
            ? t("cancel.settling")
            : t("cancel.settled", {
                credits: totals.creditsRefunded,
                idr: formatRupiah(totals.idrActual),
              })}
        </MessageBar>
      ) : null}

      {hasReady ? <ReviewNav planId={plan.planId} items={plan.items} products={products} /> : null}
      <PlanNotices notices={plan.notices ?? []} timeZone={timeZone} />
      {totals ? <PlanProgress totals={totals} timeZone={timeZone} /> : null}

      <div className="grid gap-5 lg:grid-cols-[minmax(0,1fr)_20rem] lg:items-start">
        <section aria-labelledby="plan-items" className="flex flex-col gap-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 id="plan-items" className="text-title3 text-neutral-fg1">
              {t("detail.itemsHeading")}
            </h2>
            {editable ? (
              <Button type="button" variant="outline" className="min-h-11" onClick={() => setAdding(true)} disabled={pending}>
                <Plus aria-hidden />
                {t("add.action")}
              </Button>
            ) : null}
          </div>
          <PlanItems
            items={plan.items}
            planId={plan.planId}
            planState={plan.state}
            products={products}
            thumbs={thumbs}
            customNames={customNames}
            busyItemId={busyItem}
            today={today}
            onStartNow={
              canStart
                ? (item) => itemAction(item, () => startPlanItemNow(plan.planId, plan.etag, item.itemId))
                : undefined
            }
            onRetry={canStart ? setRetrying : undefined}
            onCancel={canCancel ? setCancelling : undefined}
            onEdit={editable ? setEditing : undefined}
            onRemove={
              editable && liveItems.length > 1
                ? (item) => itemAction(item, () => patchPlan(plan.planId, plan.etag, { removeItemIds: [item.itemId] }))
                : undefined
            }
            onFixEngine={editable ? () => setLookEditor("engine") : undefined}
          />
        </section>
        <div className="flex flex-col gap-4 lg:sticky lg:top-4">
          {active ? (
            <LiveItemPanel planId={plan.planId} items={plan.items} products={products} customNames={customNames} />
          ) : null}
          <SeriesCheckCard
            plan={plan}
            products={products}
            onChecked={() => void reload()}
            onRetry={active && canStart ? setRetrying : undefined}
          />
          <SeriesLookCard
            presets={presets}
            value={{ presetId: plan.seriesLook.presetId, useStorePhotos: plan.seriesLook.useStorePhotos }}
            engine={plan.seriesLook.imageEngine}
            look={plan.seriesLook}
            onEdit={editable ? () => setLookEditor("look") : undefined}
            disabled={pending || stale}
          />
          {active && canCancel ? (
            <Button
              type="button"
              variant="outline"
              className="min-h-11 self-start"
              disabled={pending}
              onClick={() => setConfirmCancel(true)}
            >
              <CircleStop aria-hidden />
              {pending && busyItem === null ? t("cancel.cancelling") : t("cancel.action")}
            </Button>
          ) : null}
        </div>
      </div>

      {active ? <DraftItemsBar plan={plan} onPlan={setPlan} onError={handleError} canEdit={editable} /> : null}

      {confirmCancel ? (
        <PlanCancelDialog
          open
          onOpenChange={setConfirmCancel}
          onConfirm={() =>
            startTransition(async () => {
              const result = await cancelPlan(plan.planId, plan.etag);
              handle(result);
              if (result.ok) {
                lastTotals.current = "";
                setSettleUntil(Date.now() + SETTLE_MS);
              }
            })
          }
        />
      ) : null}
      {cancelling ? (
        <ItemCancelDialog
          open
          name={nameOf(cancelling)}
          onOpenChange={(open) => {
            if (!open) setCancelling(null);
          }}
          onConfirm={() => {
            const item = cancelling;
            setCancelling(null);
            itemAction(item, () => cancelPlanItem(plan.planId, plan.etag, item.itemId));
          }}
        />
      ) : null}
      {retrying ? (
        <RetryDialog
          planId={plan.planId}
          item={retrying}
          name={nameOf(retrying)}
          pending={pending}
          onOpenChange={(open) => {
            if (!open) setRetrying(null);
          }}
          onConfirm={(item, estimateKey) => {
            setRetrying(null);
            itemAction(item, () => retryPlanItem(plan.planId, plan.etag, item.itemId, estimateKey));
          }}
        />
      ) : null}
      {editing ? (
        <ItemBriefSheet
          planId={plan.planId}
          etag={plan.etag}
          item={editing}
          product={productOptions.find((p) => p.skuClusterId === editing.productSkuClusterId) ?? null}
          productName={nameOf(editing)}
          channels={channels}
          onOpenChange={(open) => {
            if (!open) setEditing(null);
          }}
          onSaved={setPlan}
        />
      ) : null}
      {adding && today ? (
        <PlanAddSheet
          plan={plan}
          productOptions={productOptions}
          today={today}
          onOpenChange={setAdding}
          onSaved={setPlan}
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
          onSaved={setPlan}
        />
      ) : null}
    </div>
  );
}
