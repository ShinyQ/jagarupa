"use client";

import { useCallback, useEffect, useId, useState, useTransition } from "react";

import { useLocale, useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { CheckCircle2, PencilLine } from "lucide-react";

import { usePackText } from "@/components/listing-pack/use-pack-text";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";
import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import { Tag } from "@/components/ui/tag";
import type { ActionErrorCode, ActionErrorPayload } from "@/lib/actions/action-result";
import { decideApproval, getRunApproval } from "@/lib/actions/approval/approval.actions";
import { formatDateTime } from "@/lib/i18n/format";
import { localizeError } from "@/lib/i18n/error-message";
import { isLocale } from "@/lib/i18n/locale";
import { studioRevisionHref } from "@/lib/nav/seller-menu";
import type { ApprovalRequest, OpenItem } from "@/lib/types/approval";

import { ClearanceDialog } from "./clearance-dialog";
import { ExcludedAssets } from "./excluded-assets";
import { OpenItemList, openItemKey } from "./open-item-list";
import { RequestHistory } from "./request-history";
import { type RevisePayload, ReviseSheet } from "./revise-sheet";
import { ApprovalStateBadge } from "./state-badge";

/** Errors after which the server view changed: reload it (FR-012, US1). */
const RELOAD_CODES: readonly ActionErrorCode[] = [
  "APPROVAL_STALE",
  "APPROVAL_CONFLICT",
  "APPROVAL_OPEN_ITEMS",
  "APPROVAL_NO_ELIGIBLE_ASSETS",
  "APPROVAL_INVALID_TRANSITION",
  "FINDING_NOT_OPEN",
];

const HARD_BLOCKS = new Set(["no_eligible_assets", "stale", "terminal"]);

/**
 * Seller approval on the result screen (010 US1, FR-012 to FR-015): plain
 * summary, eligible and excluded assets, open items, "Setujui" (two taps
 * with no open items) and "Revisi". Replays show `not_applicable` without
 * actions. After approval the page refreshes so the listing pack unlocks.
 */
export function ApprovalPanel({
  runId,
  initial,
  refreshKey,
}: {
  runId: string;
  initial: ApprovalRequest | null;
  /** Changes when the run ends so the panel reloads the view. */
  refreshKey?: number | null;
}) {
  const t = useTranslations("approval");
  const te = useTranslations("errors");
  const tc = useTranslations("common");
  const { channelLabel } = usePackText();
  const router = useRouter();
  const rawLocale = useLocale();
  const locale = isLocale(rawLocale) ? rawLocale : "id";
  const headingId = useId();

  const [approval, setApproval] = useState<ApprovalRequest | null>(initial);
  const [loadFailed, setLoadFailed] = useState(false);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [notice, setNotice] = useState<"reloaded" | "approved" | null>(null);
  const [acks, setAcks] = useState<Set<string>>(() => new Set());
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [reviseOpen, setReviseOpen] = useState(false);
  const [clearItem, setClearItem] = useState<OpenItem | null>(null);
  const [pending, startTransition] = useTransition();

  const reload = useCallback(async () => {
    const result = await getRunApproval(runId);
    if (result.ok) {
      setApproval(result.data);
      setLoadFailed(false);
    } else {
      setLoadFailed(true);
    }
  }, [runId]);

  // The request is created right after the run ends; retry a few times while
  // the view still says the run has not finished.
  useEffect(() => {
    if (refreshKey === undefined || refreshKey === null) return;
    let cancelled = false;
    let attempts = 0;
    let timer: ReturnType<typeof setTimeout> | undefined;
    const load = async () => {
      const result = await getRunApproval(runId);
      if (cancelled) return;
      if (!result.ok) {
        setLoadFailed(true);
        return;
      }
      setApproval(result.data);
      setLoadFailed(false);
      if (result.data.notApplicableReason === "run_not_succeeded" && attempts < 3) {
        attempts += 1;
        timer = setTimeout(() => void load(), 3000);
      }
    };
    void load();
    return () => {
      cancelled = true;
      if (timer) clearTimeout(timer);
    };
  }, [refreshKey, runId]);

  // Only on mount: a missing initial view is fetched once.
  useEffect(() => {
    if (initial === null && (refreshKey === undefined || refreshKey === null)) void reload();
  }, []);

  function handleError(failure: ActionErrorPayload) {
    setError(failure);
    setNotice(null);
    if (RELOAD_CODES.includes(failure.code)) {
      setNotice("reloaded");
      void reload();
    }
  }

  if (!approval) {
    return loadFailed ? (
      <MessageBar intent="error">
        {t("panel.loadError")}{" "}
        <button
          type="button"
          onClick={() => void reload()}
          className="rounded-sm font-semibold text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
        >
          {tc("retry")}
        </button>
      </MessageBar>
    ) : (
      <p role="status" className="rounded-lg border border-neutral-stroke2 bg-card p-4 text-body text-neutral-fg2">
        {t("panel.loading")}
      </p>
    );
  }

  const approvalId = approval.approvalId ?? null;
  const allowed = new Set(approval.allowedActions);
  // Without an eligible asset only "Revisi" is offered (US1 scenario 3).
  const showApprove = allowed.has("seller_approve") && approval.eligibleAssets.length > 0;
  const majorOpen = approval.openItems.filter((item) => item.kind === "major_unconfirmed");
  const safetyPending = approval.openItems.filter(
    (item) => item.kind === "safety_review" && item.composedAssetId && !acks.has(item.composedAssetId),
  );
  const hardBlocked = approval.blockedReason ? HARD_BLOCKS.has(approval.blockedReason) : false;
  const canApprove =
    !!approvalId &&
    showApprove &&
    !hardBlocked &&
    approval.eligibleAssets.length > 0 &&
    majorOpen.length === 0 &&
    safetyPending.length === 0;
  const blockedText = !showApprove && allowed.has("seller_approve")
    ? t("blocked.no_eligible_assets")
    : showApprove && !canApprove
      ? majorOpen.length > 0 || safetyPending.length > 0
        ? t("blocked.open_items")
        : approval.blockedReason
          ? t(`blocked.${approval.blockedReason}`)
          : null
      : null;
  const decisionBase = { etag: approval.etag ?? "", round: approval.round };

  function approve() {
    if (!approvalId) return;
    setError(null);
    startTransition(async () => {
      const result = await decideApproval(approvalId, {
        action: "seller_approve",
        ...decisionBase,
        acknowledgeSafetyReview: [...acks],
      });
      setConfirmOpen(false);
      if (!result.ok) {
        handleError(result.error);
        return;
      }
      setApproval(result.data);
      setNotice("approved");
      router.refresh();
    });
  }

  async function revise(payload: RevisePayload): Promise<ActionErrorPayload | null> {
    if (!approvalId) return null;
    const result = await decideApproval(approvalId, { action: "seller_revise", ...decisionBase, ...payload });
    if (result.ok) {
      router.push(studioRevisionHref(approvalId));
      return null;
    }
    if (RELOAD_CODES.includes(result.error.code)) {
      setReviseOpen(false);
      handleError(result.error);
      return null;
    }
    return result.error;
  }

  const notApplicable = approval.state === "not_applicable";
  const excludedCount = approval.excludedAssets.length;
  const eligibleCount = approval.eligibleAssets.length;
  const summary =
    approval.openItems.length === 0 && excludedCount === 0 && eligibleCount > 0
      ? t("panel.allClear")
      : t("panel.summary", { eligible: eligibleCount, excluded: excludedCount });

  return (
    <section
      aria-labelledby={headingId}
      data-testid="approval-panel"
      className="flex flex-col gap-4 rounded-lg border border-neutral-stroke2 bg-card p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 id={headingId} className="text-subtitle font-semibold text-neutral-fg1">
          {t("panel.heading")}
        </h2>
        <ApprovalStateBadge state={approval.state} />
      </div>

      {notApplicable ? (
        <p className="text-body text-neutral-fg2">
          {approval.notApplicableReason ? t(`notApplicable.${approval.notApplicableReason}`) : t("state.not_applicable")}
        </p>
      ) : (
        <>
          {approval.state === "approved" ? (
            <MessageBar intent="success" icon={<CheckCircle2 />}>
              {approval.decidedAt ? t("panel.approvedAt", { date: formatDateTime(approval.decidedAt, locale) }) : null}{" "}
              {t("panel.exportUnlocked")}
            </MessageBar>
          ) : (
            <p className="text-body text-neutral-fg1" data-testid="approval-summary">
              {summary}
            </p>
          )}

          {approval.state === "changes_requested" && approvalId ? (
            <MessageBar intent="info" icon={<PencilLine />}>
              {t("panel.revisionRequested")}{" "}
              <Link
                href={studioRevisionHref(approvalId)}
                className="rounded-sm font-semibold text-brand-foreground underline-offset-2 outline-hidden focus-ring hover:underline"
              >
                {t("panel.openRevision")}
              </Link>
            </MessageBar>
          ) : null}

          {eligibleCount > 0 ? (
            <div className="flex flex-col gap-2">
              <h3 className="text-body font-semibold text-neutral-fg1">{t("panel.eligibleHeading")}</h3>
              <ul className="flex flex-wrap gap-2">
                {approval.eligibleAssets.map((asset) => (
                  <li key={asset.composedAssetId}>
                    <Tag variant={asset.approved ? "success" : "secondary"}>
                      {asset.approved ? <CheckCircle2 aria-hidden /> : null}
                      {channelLabel({ channelId: asset.channelId, labelKey: `channels.label.${asset.channelId}` })}
                    </Tag>
                  </li>
                ))}
              </ul>
            </div>
          ) : null}

          <OpenItemList
            items={approval.openItems}
            assets={approval.eligibleAssets}
            canConfirm={allowed.has("confirm") && !!approvalId}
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
          <ExcludedAssets assets={approval.excludedAssets} />
        </>
      )}

      {notice === "reloaded" ? <MessageBar intent="info">{t("panel.reloaded")}</MessageBar> : null}
      {error ? <MessageBar intent="error">{localizeError(te, error)}</MessageBar> : null}

      {!notApplicable && (showApprove || allowed.has("seller_revise")) ? (
        <div className="flex flex-col gap-2">
          <div className="grid grid-cols-2 gap-2">
            {showApprove ? (
              <AlertDialog open={confirmOpen} onOpenChange={setConfirmOpen}>
                <AlertDialogTrigger asChild>
                  <Button
                    type="button"
                    size="lg"
                    className="min-h-11 w-full"
                    disabled={!canApprove || pending}
                    aria-describedby={blockedText ? `${headingId}-blocked` : undefined}
                    data-testid="approval-approve"
                  >
                    {pending ? t("panel.approving") : t("actions.seller_approve")}
                  </Button>
                </AlertDialogTrigger>
                <AlertDialogContent>
                  <AlertDialogHeader>
                    <AlertDialogTitle>{t("confirm.title")}</AlertDialogTitle>
                    <AlertDialogDescription>{t("confirm.body", { count: eligibleCount })}</AlertDialogDescription>
                  </AlertDialogHeader>
                  <AlertDialogFooter>
                    <AlertDialogCancel className="min-h-11">{t("confirm.cancel")}</AlertDialogCancel>
                    <AlertDialogAction
                      className="min-h-11"
                      disabled={pending}
                      data-testid="approval-approve-confirm"
                      onClick={(e) => {
                        e.preventDefault();
                        approve();
                      }}
                    >
                      {pending ? t("panel.approving") : t("actions.seller_approve")}
                    </AlertDialogAction>
                  </AlertDialogFooter>
                </AlertDialogContent>
              </AlertDialog>
            ) : null}
            {allowed.has("seller_revise") ? (
              <Button
                type="button"
                size="lg"
                variant="outline"
                className={showApprove ? "min-h-11 w-full" : "col-span-2 min-h-11 w-full"}
                disabled={pending || !approvalId}
                onClick={() => setReviseOpen(true)}
                data-testid="approval-revise"
              >
                {t("actions.seller_revise")}
              </Button>
            ) : null}
          </div>
          {blockedText ? (
            <p id={`${headingId}-blocked`} className="text-caption text-neutral-fg2">
              {blockedText}
            </p>
          ) : null}
        </div>
      ) : null}

      {approval.decisions.length > 0 ? <RequestHistory entries={approval.decisions} /> : null}

      {approvalId ? (
        <>
          <ClearanceDialog
            key={clearItem ? openItemKey(clearItem) : "none"}
            approvalId={approvalId}
            item={clearItem}
            onOpenChange={(open) => {
              if (!open) setClearItem(null);
            }}
            onConfirmed={(updated) => {
              setError(null);
              setApproval(updated);
            }}
            onError={handleError}
          />
          <ReviseSheet open={reviseOpen} onOpenChange={setReviseOpen} onSubmit={revise} />
        </>
      ) : null}
    </section>
  );
}
