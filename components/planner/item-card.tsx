"use client";

import Link from "next/link";

import {
  Clock,
  Cpu,
  ExternalLink,
  ImageIcon,
  Pencil,
  Play,
  RotateCcw,
  Trash2,
  TriangleAlert,
  XCircle,
} from "lucide-react";

import { Button, buttonVariants } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import { studioRunHref } from "@/lib/nav/seller-menu";
import { formatPlanDate, formatRupiah, isLateItem } from "@/lib/planner/format";
import {
  CANCELLABLE_ITEM_STATES,
  EDITABLE_ITEM_STATES,
  type PlanEstimateItem,
  type PlanItem,
  type PlanState,
  RETRYABLE_ITEM_STATES,
  START_NOW_ITEM_STATES,
} from "@/lib/types/planner";
import { cn } from "@/lib/utils";

import { PrecheckList } from "./precheck-list";
import { ItemStateChip } from "./state-chip";
import { usePlannerText } from "./use-planner-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export type ItemActions = {
  onEdit?: (item: PlanItem) => void;
  onRemove?: (item: PlanItem) => void;
  onStartNow?: (item: PlanItem) => void;
  onRetry?: (item: PlanItem) => void;
  onCancel?: (item: PlanItem) => void;
  onConfirmRule?: (item: PlanItem, ruleId: string, checked: boolean) => void;
  /** IMAGE_ENGINE_UNAVAILABLE fix: open the series look engine choice. */
  onFixEngine?: () => void;
};

const LIBRARY_PRODUCTS_HREF = "/app/library/products";

/** Attention codes the seller fixes by editing the item rather than by starting it. */
const EDIT_FIX = new Set(["RULES_BLOCKER", "RULES_MAJOR_UNCONFIRMED", "G1_BLOCKED"]);

/**
 * One plan item (T043, T066): product, moment date, window, state chip,
 * attention reason with its actions, findings and the item estimate.
 */
export function ItemCard({
  item,
  productName,
  thumb = null,
  planState,
  estimate,
  busy = false,
  highlighted = false,
  planId,
  today,
  ...actions
}: {
  item: PlanItem;
  productName: string;
  /** Product cover (short-lived read link); the card leads with it. */
  thumb?: string | null;
  planState: PlanState;
  estimate?: PlanEstimateItem | null;
  busy?: boolean;
  highlighted?: boolean;
  planId?: string;
  /** Plan-zone today, for the "may be late" hint. */
  today?: string;
} & ItemActions) {
  const { t, root, locale, attention, label } = usePlannerText();
  const editable = (planState === "draft" || planState === "active") && EDITABLE_ITEM_STATES.includes(item.state);
  const late = !!today && editable && isLateItem(item, today);
  const live = planState === "active";
  const code = item.attention?.code ?? null;
  const canStartNow =
    live && START_NOW_ITEM_STATES.includes(item.state) && code !== "PLAN_ESTIMATE_CHANGED" && !!actions.onStartNow;
  const canRetry = live && RETRYABLE_ITEM_STATES.includes(item.state) && !!actions.onRetry;
  const canCancel = live && CANCELLABLE_ITEM_STATES.includes(item.state) && !!actions.onCancel;
  const fixHint =
    item.attention?.fixHintKey && root.has(item.attention.fixHintKey) ? root(item.attention.fixHintKey) : null;
  const channels = item.channels.map((id) => label(`studio.channels.${id}`, id.replace(/_/g, " "))).join(", ");
  const runHref = item.latestRunId
    ? `${studioRunHref(item.latestRunId)}${planId ? `?planId=${encodeURIComponent(planId)}` : ""}`
    : null;

  return (
    <article
      className={cn(
        "flex flex-col overflow-hidden rounded-lg border bg-card",
        highlighted ? "border-status-danger-border outline-2 outline-status-danger-border" : "border-neutral-stroke2",
      )}
      aria-label={productName}
    >
      <div className="relative aspect-[4/3] w-full bg-neutral-bg3">
        {thumb ? (
          // Short-lived read link; next/image would cache it. The product name follows as the heading.
          <img
            src={thumb}
            alt=""
            loading="lazy"
            decoding="async"
            referrerPolicy="no-referrer"
            className="size-full object-cover"
          />
        ) : (
          <span className="flex size-full items-center justify-center text-neutral-fg3">
            <ImageIcon aria-hidden strokeWidth={ICON_STROKE} className="size-8" />
          </span>
        )}
        <span className="absolute top-3 left-3">
          <ItemStateChip state={item.state} />
        </span>
      </div>
      <div className="flex flex-1 flex-col gap-3 p-4">
        <div className="flex min-w-0 flex-col gap-0.5">
          <h4 className="truncate text-subtitle font-semibold text-neutral-fg1">{productName}</h4>
          <p className="text-caption text-neutral-fg3">{channels}</p>
        </div>

        <dl className="grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-caption">
          <dt className="text-neutral-fg3">{t("item.window")}</dt>
          <dd className="text-neutral-fg1">
            {t("item.windowValue", {
              start: formatPlanDate(item.window.start, locale, "short"),
              latest: formatPlanDate(item.window.latestStart, locale, "short"),
            })}
          </dd>
          <dt className="text-neutral-fg3">{t("item.startMode.label")}</dt>
          <dd className="text-neutral-fg1">{t(`item.startMode.${item.startMode}`)}</dd>
          {item.dateStatus === "unverified" ? (
            <>
              <dt className="text-neutral-fg3">{t("item.date")}</dt>
              <dd className="text-status-warning-fg">{t("calendar.unverified")}</dd>
            </>
          ) : null}
          {estimate ? (
            <>
              <dt className="text-neutral-fg3">{t("item.estimate")}</dt>
              <dd className="text-neutral-fg1 tabular-nums">
                {estimate.unavailableReason
                  ? t("estimate.unavailable")
                  : `${root("common.credits", { count: estimate.maxCredits })} \u00b7 ${t("estimate.itemTypical", { idr: formatRupiah(estimate.typicalIdr) })}`}
                {!estimate.covered && !estimate.unavailableReason ? (
                  <span className="ml-2 text-status-warning-fg">{t("estimate.notCovered")}</span>
                ) : null}
              </dd>
            </>
          ) : null}
        </dl>

        {item.attempts && item.attempts.length > 0 ? (
          <details className="group rounded-md bg-neutral-bg3">
            <summary className="flex min-h-11 cursor-pointer items-center gap-2 px-3 text-caption font-semibold text-neutral-fg1 focus-ring">
              {t("item.attemptsLabel")}
              <span className="font-normal text-neutral-fg3">{t("item.attempts", { count: item.attempts.length })}</span>
            </summary>
            <ol className="flex flex-col divide-y divide-neutral-stroke2 border-t border-neutral-stroke2 bg-card">
              {[...item.attempts]
                .sort((a, b) => b.attempt - a.attempt)
                .map((attempt) => (
                  <li key={`${attempt.attempt}:${attempt.runId}`} className="flex flex-wrap items-center gap-x-2 gap-y-0.5 px-3 py-1.5 text-caption">
                    <span className="font-semibold text-neutral-fg1">{t("item.attemptN", { n: attempt.attempt })}</span>
                    <span className="text-neutral-fg2">{t(`item.origin.${attempt.origin}`)}</span>
                    <span className="text-neutral-fg2">{t(`item.outcome.${attempt.outcome ?? "running"}`)}</span>
                    <Link
                      href={`${studioRunHref(attempt.runId)}${planId ? `?planId=${encodeURIComponent(planId)}` : ""}`}
                      className="ml-auto inline-flex min-h-11 items-center rounded-sm text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
                    >
                      {t("item.openRun")}
                    </Link>
                  </li>
                ))}
            </ol>
          </details>
        ) : null}

        {code ? (
          <MessageBar intent={item.state === "waiting_credits" ? "warning" : "error"} icon={<TriangleAlert />} layout="multiline">
            <span className="font-semibold">{attention(code)}</span>
            {fixHint ? <span className="block">{fixHint}</span> : null}
            {item.attention?.ruleId ? (
              <span className="block font-mono text-caption">{item.attention.ruleId}</span>
            ) : null}
            {code === "PRODUCT_NOT_READY" ? (
              <Link
                href={`${LIBRARY_PRODUCTS_HREF}/${encodeURIComponent(item.productSkuClusterId)}`}
                className="mt-1 inline-flex min-h-11 items-center gap-1 rounded-sm font-semibold text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
              >
                <ImageIcon aria-hidden className="size-4" strokeWidth={ICON_STROKE} />
                {t("item.fixProduct")}
              </Link>
            ) : null}
            {code === "IMAGE_ENGINE_UNAVAILABLE" && actions.onFixEngine ? (
              <Button type="button" variant="outline" className="mt-1 min-h-11" onClick={actions.onFixEngine} disabled={busy}>
                <Cpu aria-hidden />
                {t("item.fixEngine")}
              </Button>
            ) : null}
          </MessageBar>
        ) : null}

        {late ? (
          <MessageBar intent="warning" icon={<Clock />}>
            {t("item.late")}
          </MessageBar>
        ) : null}

        {item.findings && item.findings.length > 0 && editable ? (
          <PrecheckList
            findings={item.findings}
            confirmed={item.confirmedMajorRuleIds ?? []}
            onConfirm={
              actions.onConfirmRule ? (ruleId, checked) => actions.onConfirmRule?.(item, ruleId, checked) : undefined
            }
            disabled={busy}
          />
        ) : null}

        <div className="mt-auto flex flex-wrap gap-2">
          {runHref ? (
            <Link href={runHref} className={buttonVariants({ variant: "outline", className: "min-h-11" })}>
              <ExternalLink aria-hidden />
              {item.state === "ready" ? t("item.review") : t("item.openRun")}
            </Link>
          ) : null}
          {canStartNow ? (
            <Button type="button" className="min-h-11" disabled={busy} onClick={() => actions.onStartNow?.(item)}>
              <Play aria-hidden />
              {t("item.startNow")}
            </Button>
          ) : null}
          {canRetry ? (
            <Button
              type="button"
              variant={code && !EDIT_FIX.has(code) ? "primary" : "outline"}
              className="min-h-11"
              disabled={busy}
              onClick={() => actions.onRetry?.(item)}
            >
              <RotateCcw aria-hidden />
              {t("item.retry")}
            </Button>
          ) : null}
          {editable && actions.onEdit ? (
            <Button type="button" variant="outline" className="min-h-11" disabled={busy} onClick={() => actions.onEdit?.(item)}>
              <Pencil aria-hidden />
              {t("item.edit")}
            </Button>
          ) : null}
          {editable && actions.onRemove ? (
            <Button type="button" variant="subtle" className="min-h-11" disabled={busy} onClick={() => actions.onRemove?.(item)}>
              <Trash2 aria-hidden />
              {t("item.remove")}
            </Button>
          ) : null}
          {canCancel ? (
            <Button type="button" variant="subtle" className="min-h-11" disabled={busy} onClick={() => actions.onCancel?.(item)}>
              <XCircle aria-hidden />
              {t("item.cancel")}
            </Button>
          ) : null}
        </div>
      </div>
    </article>
  );
}
