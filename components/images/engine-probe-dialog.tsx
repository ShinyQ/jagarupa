"use client";

import { useEffect, useId, useState, useTransition } from "react";

import Link from "next/link";

import { useTranslations } from "next-intl";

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
import { ProgressBar } from "@/components/ui/progress-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { listProbeScenes } from "@/lib/actions/images/catalog.actions";
import { startEngineProbe } from "@/lib/actions/images/probe.actions";
import type {
  GuardrailBlockedData,
  ProgressData,
  TerminalData,
  WaitingQuotaData,
} from "@/lib/actions/runs/runs.types";
import { useRunEvents } from "@/lib/hooks/use-run-events";
import { localizeError } from "@/lib/i18n/error-message";
import { formatRupiah } from "@/lib/i18n/format";
import type {
  EngineSwitchedData,
  ImageGeneratedData,
  ImageProbeResult,
  ProbeRatio,
  ProbeScene,
} from "@/lib/types/images";

import { GenerationThumb } from "./generation-thumb";
import { EngineSwitchedEvent } from "./timeline/engine-switched";
import { useEngineText } from "./use-engine-text";

const RATIO_KEYS: Record<ProbeRatio, "square" | "portrait" | "story"> = {
  "1:1": "square",
  "4:5": "portrait",
  "9:16": "story",
};

type ScenesState =
  | { status: "loading" }
  | { status: "ready"; items: ProbeScene[] }
  | { status: "error" };

/**
 * Engine probe (US5, FR-057, FR-058): pick a fixed scene and a ratio, start
 * an `image_probe` run, follow it and show the image, cost and safety result.
 * Loaded on first open by `EngineProbeLauncher`.
 */
export default function EngineProbeDialog({
  engineId,
  allowFallback,
  onClose,
}: {
  engineId: string;
  allowFallback: boolean;
  onClose: () => void;
}) {
  const { t, engineLabel } = useEngineText();
  const te = useTranslations("errors");
  const ids = useId();
  const engine = engineLabel(engineId);
  const [scenes, setScenes] = useState<ScenesState>({ status: "loading" });
  const [sceneId, setSceneId] = useState<string | null>(null);
  const [ratio, setRatio] = useState<ProbeRatio>("1:1");
  const [runId, setRunId] = useState<string | null>(null);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  useEffect(() => {
    let cancelled = false;
    void listProbeScenes().then((result) => {
      if (cancelled) return;
      if (!result.ok) {
        setScenes({ status: "error" });
        return;
      }
      setScenes({ status: "ready", items: result.data.items });
      const first = result.data.items[0];
      if (first) {
        setSceneId(first.id);
        if (!first.ratios.includes("1:1") && first.ratios[0])
          setRatio(first.ratios[0]);
      }
    });
    return () => {
      cancelled = true;
    };
  }, []);

  const scene =
    scenes.status === "ready"
      ? scenes.items.find((item) => item.id === sceneId)
      : undefined;

  function chooseScene(next: ProbeScene) {
    setSceneId(next.id);
    if (!next.ratios.includes(ratio) && next.ratios[0])
      setRatio(next.ratios[0]);
  }

  function start() {
    if (!sceneId) return;
    setError(null);
    startTransition(async () => {
      const result = await startEngineProbe({
        engineId,
        sceneId,
        ratio,
        allowFallback,
      });
      if (!result.ok) {
        setError(result.error);
        return;
      }
      setRunId(result.data.runId);
    });
  }

  function sceneLabel(item: ProbeScene) {
    return t.has(item.labelKey) ? t(item.labelKey) : item.id;
  }

  const optionClass =
    "flex min-h-11 cursor-pointer items-center gap-3 rounded-md px-2 text-body text-neutral-fg1 hover:bg-subtle-hover";

  return (
    <Dialog open onOpenChange={(next) => (next ? undefined : onClose())}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t("images.probe.title", { engine })}</DialogTitle>
          <DialogDescription>{t("images.probe.description")}</DialogDescription>
        </DialogHeader>

        {runId ? (
          <ProbeRunStatus runId={runId} />
        ) : scenes.status === "loading" ? (
          <p className="text-body text-neutral-fg2" role="status">
            {t("common.loading")}
          </p>
        ) : scenes.status === "error" ? (
          <MessageBar intent="error">{t("images.probe.loadError")}</MessageBar>
        ) : (
          <div className="flex flex-col gap-4">
            <fieldset className="flex flex-col gap-1">
              <legend className="text-body font-semibold text-neutral-fg1">
                {t("images.probe.sceneLabel")}
              </legend>
              {scenes.items.map((item) => {
                const id = `${ids}-scene-${item.id}`;
                return (
                  <label key={item.id} htmlFor={id} className={optionClass}>
                    <input
                      id={id}
                      type="radio"
                      name={`${ids}-scene`}
                      value={item.id}
                      checked={sceneId === item.id}
                      disabled={pending}
                      onChange={() => chooseScene(item)}
                      className="size-5 accent-primary focus-ring"
                    />
                    <span>{sceneLabel(item)}</span>
                  </label>
                );
              })}
            </fieldset>
            <fieldset className="flex flex-col gap-1">
              <legend className="text-body font-semibold text-neutral-fg1">
                {t("images.probe.ratioLabel")}
              </legend>
              <div className="flex flex-wrap gap-x-4">
                {(scene?.ratios ?? []).map((option) => {
                  const id = `${ids}-ratio-${RATIO_KEYS[option]}`;
                  return (
                    <label key={option} htmlFor={id} className={optionClass}>
                      <input
                        id={id}
                        type="radio"
                        name={`${ids}-ratio`}
                        value={option}
                        checked={ratio === option}
                        disabled={pending}
                        onChange={() => setRatio(option)}
                        className="size-5 accent-primary focus-ring"
                      />
                      <span>
                        {t(`images.probe.ratio.${RATIO_KEYS[option]}`)}
                      </span>
                    </label>
                  );
                })}
              </div>
            </fieldset>
          </div>
        )}

        {error ? (
          <MessageBar intent="error" layout="multiline">
            {localizeError(te, error)}
          </MessageBar>
        ) : null}

        <DialogFooter>
          {runId ? (
            <Button asChild variant="outline" size="lg" className="min-h-11">
              <Link href={`/app/runs/${runId}`}>
                {t("images.probe.viewRun")}
              </Link>
            </Button>
          ) : null}
          <Button
            type="button"
            variant={runId ? "primary" : "outline"}
            size="lg"
            className="min-h-11"
            onClick={onClose}
          >
            {t("images.probe.close")}
          </Button>
          {runId ? null : (
            <Button
              type="button"
              variant="primary"
              size="lg"
              className="min-h-11"
              disabled={pending || !sceneId || scenes.status !== "ready"}
              onClick={start}
            >
              {pending ? t("images.probe.starting") : t("images.probe.start")}
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

/** Live probe status from the run event stream (001 hook). */
function ProbeRunStatus({ runId }: { runId: string }) {
  const { t, engineLabel, creditsText } = useEngineText();
  const te = useTranslations("errors");
  const { events, errorCode } = useRunEvents(runId);

  const generated = [...events]
    .reverse()
    .find((e) => e.type === "image.generated")?.data as
    ImageGeneratedData | undefined;
  const switched = events.find((e) => e.type === "image.engine_switched")
    ?.data as EngineSwitchedData | undefined;
  const blocked = events.find((e) => e.type === "guardrail.blocked")?.data as
    GuardrailBlockedData | undefined;
  const terminalEvent = events.find(
    (e) =>
      e.type === "run.succeeded" ||
      e.type === "run.failed" ||
      e.type === "run.cancelled",
  );
  const terminal = terminalEvent?.data as TerminalData | undefined;
  const result = terminal?.result as Partial<ImageProbeResult> | undefined;
  const last = events.at(-1);
  const progress = [...events].reverse().find((e) => e.type === "run.progress")
    ?.data as ProgressData | undefined;

  let statusText = t("images.probe.running");
  if (last?.type === "status.waiting_quota") {
    const data = last.data as unknown as WaitingQuotaData;
    statusText = data.resource
      ? t("images.waiting.engine", {
          engine: engineLabel(data.resource),
          position: data.position,
        })
      : t("runs.events.waitingQuota", { position: data.position });
  } else if (progress?.messageKey === "images.progress.rendering") {
    statusText = t("images.progress.rendering", {
      engine: engineLabel(String(progress.params?.engine ?? "")),
    });
  }

  const safetyAction = result?.safetyAction ?? generated?.safetyAction;
  const safetyKey = safetyAction ? `images.safety.${safetyAction}` : null;
  const failureCode =
    terminal?.code ?? blocked?.reasonCode ?? errorCode ?? null;

  return (
    <div className="flex flex-col gap-3">
      {switched ? (
        <MessageBar intent="info" layout="multiline">
          <EngineSwitchedEvent data={switched} />
        </MessageBar>
      ) : null}
      {!terminalEvent && !errorCode ? (
        <div className="flex flex-col gap-2">
          <p
            className="text-body text-neutral-fg2"
            role="status"
            aria-live="polite"
          >
            {statusText}
          </p>
          {typeof progress?.percent === "number" ? (
            <ProgressBar value={progress.percent} aria-label={statusText} />
          ) : null}
        </div>
      ) : null}
      {generated ? (
        <div className="flex flex-col gap-2">
          <h3 className="text-body font-semibold text-neutral-fg1">
            {t("images.probe.result")}
          </h3>
          <GenerationThumb
            generationId={generated.generationId}
            alt={t("images.generated.alt", {
              engine: engineLabel(generated.engineId),
            })}
            width={generated.width}
            height={generated.height}
          />
        </div>
      ) : null}
      {terminal?.state === "succeeded" ? (
        <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1 text-body">
          <dt className="text-neutral-fg3">{t("images.probe.cost")}</dt>
          <dd className="text-neutral-fg1 tabular-nums">
            {t("images.probe.costValue", {
              idr: formatRupiah(result?.costIdr ?? generated?.costIdr ?? 0),
              credits: creditsText(terminal.credits?.actual ?? 0),
            })}
          </dd>
          {safetyKey && t.has(safetyKey) ? (
            <>
              <dt className="text-neutral-fg3">{t("images.probe.safety")}</dt>
              <dd
                className={
                  safetyAction === "needs_review"
                    ? "font-semibold text-status-warning-fg"
                    : "text-neutral-fg1"
                }
              >
                {t(safetyKey)}
              </dd>
            </>
          ) : null}
        </dl>
      ) : null}
      {(terminal && terminal.state !== "succeeded") || errorCode ? (
        <MessageBar intent="error" layout="multiline">
          {failureCode && te.has(failureCode)
            ? `${t("images.probe.failed")} ${te(failureCode)}`
            : t("images.probe.failed")}
        </MessageBar>
      ) : null}
    </div>
  );
}
