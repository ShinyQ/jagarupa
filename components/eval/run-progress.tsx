"use client";

import { useEffect, useMemo, useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";

import { Square } from "lucide-react";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";
import { Badge, type BadgeColor } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import { ProgressBar } from "@/components/ui/progress-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { cancelEvalRun } from "@/lib/actions/ops-eval/cancel-run";
import { useEvalRunEvents } from "@/lib/hooks/use-eval-run-events";
import { localizeError } from "@/lib/i18n/error-message";
import {
  EVAL_ACTIVE_STATES,
  type EvalBriefState,
  type EvalRunDoc,
  type EvalRunState,
} from "@/lib/types/eval";

import { BudgetCard } from "./budget-card";
import { EvalStateBadge } from "./eval-badges";

const DONE_STATES = new Set(["done", "complete", "completed", "succeeded", "failed", "skipped", "cancelled", "refused", "error"]);

const BRIEF_COLOR: Record<string, BadgeColor> = {
  running: "informative",
  done: "success",
  complete: "success",
  succeeded: "success",
  refused: "danger",
  failed: "danger",
  error: "danger",
  skipped: "warning",
  cancelled: "neutral",
};

function key(b: { briefId?: string; engineId?: string }) {
  return `${b.briefId ?? ""}|${b.engineId ?? ""}`;
}

/** Live per-brief progress and consumed budget of an eval run (FR-016). */
export function RunProgress({ run }: { run: EvalRunDoc }) {
  const t = useTranslations("eval");
  const te = useTranslations("errors");
  const router = useRouter();
  const active = EVAL_ACTIVE_STATES.includes(run.state);
  const stream = useEvalRunEvents(run.evalRunId, { enabled: active });
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  const { briefs, consumed, current } = useMemo(() => {
    const map = new Map<string, EvalBriefState>();
    for (const b of run.briefs) map.set(key(b), { ...b });
    let spent = { ...run.consumed };
    let running: { briefId: string; engineId: string } | null = null;
    for (const e of stream.events) {
      if ((e.type === "eval.brief_started" || e.type === "eval.brief_done") && e.briefId) {
        const k = key(e);
        const prev = map.get(k);
        const state = e.type === "eval.brief_started" ? "running" : (e.state ?? "done");
        map.set(k, {
          briefId: e.briefId,
          engineId: e.engineId ?? prev?.engineId ?? "",
          state,
          runId: prev?.runId ?? null,
          resultId: e.resultId ?? prev?.resultId ?? null,
        });
        running = e.type === "eval.brief_started" ? { briefId: e.briefId, engineId: e.engineId ?? "" } : running;
      }
      if (e.type === "eval.budget") {
        spent = {
          imageCalls: e.imageCalls ?? spent.imageCalls,
          usd: e.usd ?? spent.usd,
          durationS: e.durationS ?? spent.durationS,
        };
      }
    }
    return { briefs: [...map.values()], consumed: spent, current: running };
  }, [run, stream.events]);

  const liveState = (stream.state as EvalRunState | null) ?? run.state;
  const isActive = EVAL_ACTIVE_STATES.includes(liveState);
  const done = briefs.filter((b) => DONE_STATES.has(b.state)).length;

  useEffect(() => {
    if (stream.status === "closed" && active) router.refresh();
  }, [stream.status, active, router]);

  function cancel() {
    setError(null);
    startTransition(async () => {
      const res = await cancelEvalRun(run.evalRunId);
      setConfirmOpen(false);
      if (!res.ok) {
        setError(res.error);
        return;
      }
      router.refresh();
    });
  }

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
      <Card className="lg:col-span-2">
        <div className="p-4 md:p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-subtitle text-neutral-fg1">{t("progress.title")}</h2>
            <div className="flex items-center gap-2">
              <EvalStateBadge state={liveState} />
              {active ? (
                <span className="text-caption text-neutral-fg3" aria-live="polite">
                  {t(`progress.status.${stream.status}`)}
                </span>
              ) : null}
            </div>
          </div>
          <p className="mt-2 metric text-[14px] leading-5 text-neutral-fg2">
            {t("progress.briefs", { done, total: briefs.length })}
          </p>
          <ProgressBar
            className="mt-2"
            size="lg"
            variant="success"
            value={done}
            max={Math.max(1, briefs.length)}
            aria-label={t("progress.title")}
          />
          {current && isActive ? (
            <p className="mt-2 text-caption text-neutral-fg3">
              {t("progress.current", { brief: current.briefId, engine: current.engineId })}
            </p>
          ) : null}
          <ul className="mt-3 flex flex-wrap gap-1.5">
            {briefs.map((b) => (
              <li key={key(b)}>
                <Badge
                  appearance="tint"
                  color={BRIEF_COLOR[b.state] ?? "neutral"}
                  className="font-mono font-medium"
                >
                  {b.briefId}
                  <span className="opacity-75">{b.engineId}</span>
                </Badge>
              </li>
            ))}
          </ul>
          {run.error ? (
            <MessageBar intent="error" className="mt-3">
              {t("run.error", { error: run.error })}
            </MessageBar>
          ) : null}
          {error ? (
            <MessageBar intent="error" className="mt-3">
              {localizeError(te, error)}
            </MessageBar>
          ) : null}
          {isActive ? (
            <Button
              type="button"
              variant="outline"
              className="mt-4"
              disabled={pending || liveState === "cancelling"}
              onClick={() => setConfirmOpen(true)}
            >
              <Square aria-hidden />
              {pending || liveState === "cancelling" ? t("run.cancelling") : t("run.cancel")}
            </Button>
          ) : null}
        </div>
      </Card>
      <BudgetCard budget={run.budget} consumed={consumed} />

      <AlertDialog open={confirmOpen} onOpenChange={setConfirmOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{t("run.cancelConfirmTitle")}</AlertDialogTitle>
            <AlertDialogDescription>{t("run.cancelConfirmBody")}</AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={pending}>{t("launcher.cancel")}</AlertDialogCancel>
            <AlertDialogAction
              disabled={pending}
              onClick={(event) => {
                event.preventDefault();
                cancel();
              }}
            >
              {t("run.cancel")}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}
