"use client";

import { useCallback, useEffect, useState, useTransition } from "react";

import { useTranslations } from "next-intl";

import { Check, SkipForward, X } from "lucide-react";

import { Kbd } from "@/components/ops/kbd";
import { Button } from "@/components/ui/button";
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

  const engine = r.engineServed ?? r.engineRequested;

  return (
    <div className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(320px,380px)]">
      <div className="flex min-w-0 flex-col gap-2">
        <EvalThumb
          src={thumb?.url}
          alt={t("imageAlt", { brief: r.briefId, engine })}
          fallbackLabel={t("imageAlt", { brief: r.briefId, engine: r.engineRequested })}
          className="aspect-square w-full bg-neutral-bg3 lg:aspect-auto lg:h-[min(72vh,760px)]"
          fit="contain"
        />
      </div>

      <div className="flex min-w-0 flex-col gap-4 rounded-lg border border-neutral-stroke2 bg-card p-4 md:p-5 lg:sticky lg:top-4 lg:self-start">
        <div className="flex flex-col gap-2">
          <div className="flex items-baseline justify-between gap-3">
            <p className="min-w-0 truncate font-mono text-subtitle text-neutral-fg1">{r.briefId}</p>
            <p className="shrink-0 font-display text-title3 metric text-neutral-fg1" aria-live="polite">
              {t("progress", { index: index + 1, total: items.length })}
            </p>
          </div>
          <p className="truncate font-mono text-caption text-neutral-fg3">{engine}</p>
          <div
            aria-hidden
            className="h-1 w-full overflow-hidden rounded-full bg-neutral-bg3"
          >
            <div
              className="h-full rounded-full bg-teal-500 transition-[width] duration-200 ease-jr motion-reduce:transition-none"
              style={{ width: `${(index / Math.max(1, items.length)) * 100}%` }}
            />
          </div>
        </div>

        <p className="text-subtitle text-neutral-fg1">{t("question")}</p>

        <div className="grid grid-cols-2 gap-2">
          <Button
            type="button"
            variant="primary"
            size="lg"
            disabled={pending}
            onClick={() => submit(true)}
          >
            <Check aria-hidden />
            {pending ? t("saving") : t("pass")}
            <Kbd onFill>1</Kbd>
          </Button>
          <Button
            type="button"
            variant="destructive"
            size="lg"
            disabled={pending}
            onClick={() => submit(false)}
          >
            <X aria-hidden />
            {t("fail")}
            <Kbd onFill>2</Kbd>
          </Button>
        </div>

        <fieldset className="flex flex-col gap-1.5">
          <legend className="mb-1.5 text-caption font-semibold text-neutral-fg3">{t("hardGates")}</legend>
          {HARD_GATE_IDS.map((gateId, i) => {
            const failed = gates[gateId] === "fail";
            return (
              <button
                key={gateId}
                type="button"
                aria-pressed={failed}
                onClick={() => toggleGate(gateId)}
                className={cn(
                  "flex min-h-11 items-center justify-between gap-3 rounded-md px-3 text-left text-[14px] leading-5 outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none",
                  failed
                    ? "bg-status-danger-bg text-status-danger-fg"
                    : "bg-neutral-bg3 text-neutral-fg1 hover:bg-neutral-bg4",
                )}
              >
                <span className="flex min-w-0 items-center gap-2">
                  <Kbd>{i + 3}</Kbd>
                  <span className="min-w-0">{t(`gate.${gateId}`)}</span>
                </span>
                <span
                  className={cn(
                    "inline-flex h-6 shrink-0 items-center rounded-full px-2.5 text-caption font-semibold",
                    failed
                      ? "bg-crimson text-white"
                      : "bg-status-success-bg text-status-success-fg",
                  )}
                >
                  {failed ? t("gateFail") : t("gatePass")}
                </span>
              </button>
            );
          })}
        </fieldset>

        {error ? (
          <MessageBar intent="error">{localizeError(te, error)}</MessageBar>
        ) : null}

        <Button type="button" variant="subtle" disabled={pending} onClick={next}>
          <SkipForward aria-hidden />
          {t("skip")}
          <Kbd>S</Kbd>
        </Button>

        <p className="sr-only">{t("keyboardHint")}</p>
        <ul
          aria-hidden
          className="flex flex-wrap gap-x-3 gap-y-1.5 border-t border-neutral-stroke2 pt-3 text-caption text-neutral-fg3"
        >
          <li className="inline-flex items-center gap-1.5">
            <Kbd>1</Kbd>
            {t("pass")}
          </li>
          <li className="inline-flex items-center gap-1.5">
            <Kbd>2</Kbd>
            {t("fail")}
          </li>
          <li className="inline-flex items-center gap-1.5">
            <Kbd>3</Kbd>
            <Kbd>4</Kbd>
            <Kbd>5</Kbd>
            {t("hardGates")}
          </li>
          <li className="inline-flex items-center gap-1.5">
            <Kbd>S</Kbd>
            {t("skip")}
          </li>
        </ul>
      </div>
    </div>
  );
}
