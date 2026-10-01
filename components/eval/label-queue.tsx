"use client";

import { useCallback, useEffect, useState, useTransition } from "react";

import { useTranslations } from "next-intl";

import { Check, SkipForward, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { addHumanLabel } from "@/lib/actions/ops-eval/add-label";
import { localizeError } from "@/lib/i18n/error-message";
import { HARD_GATE_IDS, type EvalResultItem, type HardGateId } from "@/lib/types/eval";
import { cn } from "@/lib/utils";

import { EvalThumb } from "./eval-thumb";

type GateState = Record<HardGateId, "pass" | "fail">;

const ALL_PASS: GateState = { "SLP-G01": "pass", "SLP-G02": "pass", "SLP-G03": "pass" };

/**
 * Human labeling (FR-026): one image per screen, pass or fail plus the three
 * hard gates. Keyboard: 1 pass, 2 fail, 3 to 5 toggle gates, S skip. Touch
 * targets are at least 44px.
 */
export function LabelQueue({ items }: { items: EvalResultItem[] }) {
  const t = useTranslations("eval.labels");
  const te = useTranslations("errors");
  const [index, setIndex] = useState(0);
  const [gates, setGates] = useState<GateState>(ALL_PASS);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  const item = items[index];

  const next = useCallback(() => {
    setGates(ALL_PASS);
    setIndex((i) => i + 1);
  }, []);

  const submit = useCallback(
    (pass: boolean) => {
      if (!item || pending) return;
      setError(null);
      startTransition(async () => {
        const res = await addHumanLabel(item.result.id, {
          pass,
          hardGates: HARD_GATE_IDS.map((gateId) => ({ gateId, result: gates[gateId] })),
        });
        if (!res.ok && res.error.code !== "EVAL_LABEL_DUPLICATE") {
          setError(res.error);
          return;
        }
        next();
      });
    },
    [item, pending, gates, next],
  );

  const toggleGate = useCallback((gateId: HardGateId) => {
    setGates((g) => ({ ...g, [gateId]: g[gateId] === "pass" ? "fail" : "pass" }));
  }, []);

  useEffect(() => {
    function onKey(event: KeyboardEvent) {
      const target = event.target as HTMLElement | null;
      if (target && ["INPUT", "SELECT", "TEXTAREA"].includes(target.tagName)) return;
      if (event.metaKey || event.ctrlKey || event.altKey) return;
      const k = event.key.toLowerCase();
      if (k === "1") submit(true);
      else if (k === "2") submit(false);
      else if (k === "3") toggleGate("SLP-G01");
      else if (k === "4") toggleGate("SLP-G02");
      else if (k === "5") toggleGate("SLP-G03");
      else if (k === "s") next();
      else return;
      event.preventDefault();
    }
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [submit, toggleGate, next]);

  if (!item) {
    return (
      <EmptyState
        title={t("finished")}
        className="rounded-lg border border-neutral-stroke2 bg-card"
        size="sm"
        tone="success"
      />
    );
  }

  const r = item.result;
  const thumb = item.thumbnails.find((th) => th.channelId) ?? item.thumbnails[0];

  return (
    <Card>
      <div className="flex flex-col gap-4 p-4 md:flex-row">
        <EvalThumb
          src={thumb?.url}
          alt={t("imageAlt", { brief: r.briefId, engine: r.engineServed ?? r.engineRequested })}
          fallbackLabel={t("imageAlt", { brief: r.briefId, engine: r.engineRequested })}
          className="aspect-square w-full md:w-[min(60vh,560px)]"
          fit="contain"
        />
        <div className="flex min-w-0 flex-1 flex-col gap-3">
          <div className="flex items-baseline justify-between gap-2">
            <p className="font-mono text-subtitle text-neutral-fg1">
              {r.briefId} <span className="text-body text-neutral-fg3">{r.engineServed ?? r.engineRequested}</span>
            </p>
            <p className="metric text-caption text-neutral-fg3" aria-live="polite">
              {t("progress", { index: index + 1, total: items.length })}
            </p>
          </div>
          <p className="text-body text-neutral-fg1">{t("question")}</p>

          <fieldset className="flex flex-col gap-2">
            <legend className="text-body font-semibold text-neutral-fg1">{t("hardGates")}</legend>
            {HARD_GATE_IDS.map((gateId, i) => {
              const failed = gates[gateId] === "fail";
              return (
                <button
                  key={gateId}
                  type="button"
                  aria-pressed={failed}
                  onClick={() => toggleGate(gateId)}
                  className={cn(
                    "flex min-h-11 items-center justify-between gap-3 rounded-md border px-3 text-left text-body outline-hidden focus-ring transition-colors duration-100 ease-fluent motion-reduce:transition-none",
                    failed
                      ? "border-status-danger-border bg-status-danger-bg text-status-danger-fg"
                      : "border-neutral-stroke1 bg-card text-neutral-fg1 hover:bg-subtle-hover",
                  )}
                >
                  <span>
                    <span className="mr-2 font-mono text-caption text-neutral-fg3">{i + 3}</span>
                    {t(`gate.${gateId}`)}
                  </span>
                  <span className="font-semibold">{failed ? t("gateFail") : t("gatePass")}</span>
                </button>
              );
            })}
          </fieldset>

          {error ? (
            <MessageBar intent="error">{localizeError(te, error)}</MessageBar>
          ) : null}

          <div className="grid grid-cols-2 gap-2">
            <Button
              type="button"
              variant="primary"
              size="lg"
              className="min-h-12"
              disabled={pending}
              onClick={() => submit(true)}
            >
              <Check aria-hidden />
              {pending ? t("saving") : t("pass")}
            </Button>
            <Button
              type="button"
              variant="destructive"
              size="lg"
              className="min-h-12"
              disabled={pending}
              onClick={() => submit(false)}
            >
              <X aria-hidden />
              {t("fail")}
            </Button>
          </div>
          <Button type="button" variant="subtle" className="min-h-11" disabled={pending} onClick={next}>
            <SkipForward aria-hidden />
            {t("skip")}
          </Button>
          <p className="text-caption text-neutral-fg3">{t("keyboardHint")}</p>
        </div>
      </div>
    </Card>
  );
}
