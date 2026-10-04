"use client";

import { useEffect, useMemo, useRef } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { Check, Circle, LoaderCircle } from "lucide-react";

import { buttonVariants } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import { ProgressBar } from "@/components/ui/progress-bar";
import { KIT_PROGRESS_STEPS } from "@/lib/actions/brand/brand.types";
import type {
  GuardrailBlockedData,
  ProgressData,
  RunEvent,
  TerminalData,
} from "@/lib/actions/runs/runs.types";
import { TERMINAL_EVENT_TYPES } from "@/lib/actions/runs/runs.types";
import { useRunEvents } from "@/lib/hooks/use-run-events";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export type KitRunOutcome = {
  state: TerminalData["state"];
  code?: string;
  blocked: boolean;
};

function stepOf(event: RunEvent | undefined): string | null {
  const step = (event?.data as ProgressData | undefined)?.step ?? "";
  return step.startsWith("brandkit.") ? step.slice("brandkit.".length) : null;
}

/**
 * Follows the kit run over the resumable SSE stream (FR-009): narrates the
 * seven `brandkit.progress.*` steps, reports `brandkit.section_ready` events
 * and the terminal outcome to the parent.
 */
export function KitProgress({
  runId,
  onSectionReady,
  onTerminal,
}: {
  runId: string;
  onSectionReady: () => void;
  onTerminal: (outcome: KitRunOutcome) => void;
}) {
  const t = useTranslations("brand.review");
  const tRoot = useTranslations();
  const te = useTranslations("errors");
  const { events, status } = useRunEvents(runId);
  const seenSections = useRef(new Set<number>());
  const reported = useRef(false);

  const progress = useMemo(
    () => [...events].reverse().find((e) => e.type === "run.progress"),
    [events],
  );
  const terminalEvent = useMemo(
    () => events.find((e) => TERMINAL_EVENT_TYPES.includes(e.type)),
    [events],
  );
  const blockedEvent = useMemo(
    () => events.find((e) => e.type === "guardrail.blocked"),
    [events],
  );
  const waiting =
    !terminalEvent && events[events.length - 1]?.type === "status.waiting_quota";

  useEffect(() => {
    let fresh = false;
    for (const event of events) {
      if (event.type !== "brandkit.section_ready") continue;
      if (seenSections.current.has(event.seq)) continue;
      seenSections.current.add(event.seq);
      fresh = true;
    }
    if (fresh) onSectionReady();
  }, [events, onSectionReady]);

  const terminal = terminalEvent?.data as TerminalData | undefined;
  const blocked =
    terminal?.state === "blocked" ||
    (blockedEvent?.data as GuardrailBlockedData | undefined)?.reasonCode ===
      "category_prohibited";

  useEffect(() => {
    if (!terminal || reported.current) return;
    reported.current = true;
    onTerminal({ state: terminal.state, code: terminal.code, blocked });
  }, [terminal, blocked, onTerminal]);

  const current = stepOf(progress);
  const currentIndex = current
    ? KIT_PROGRESS_STEPS.indexOf(current as (typeof KIT_PROGRESS_STEPS)[number])
    : -1;
  const percent = (progress?.data as ProgressData | undefined)?.percent;
  const succeeded = terminal?.state === "succeeded";

  if (terminal && !succeeded) {
    const text = blocked
      ? t("blocked")
      : terminal.code && te.has(terminal.code)
        ? te(terminal.code)
        : t("failed");
    return (
      <MessageBar
        intent="error"
        layout="multiline"
        actions={
          blocked ? undefined : (
            <Link
              href="/app/brand/setup"
              className={cn(buttonVariants({ variant: "outline" }), "min-h-11")}
            >
              {t("retry")}
            </Link>
          )
        }
      >
        {text}
      </MessageBar>
    );
  }

  if (succeeded) {
    return <MessageBar intent="success">{t("done")}</MessageBar>;
  }

  const streamLabel =
    status === "live" ? t("live") : status === "reconnecting" ? t("reconnecting") : null;
  const stepText = waiting
    ? t("waiting")
    : current && tRoot.has(`brandkit.progress.${current}`)
      ? tRoot(`brandkit.progress.${current}`)
      : tRoot("brandkit.progress.prepare");

  return (
    <Card className="p-4 md:p-5">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-subtitle text-neutral-fg1" role="status" aria-live="polite">
          {stepText}
        </p>
        {streamLabel ? (
          <span className="inline-flex h-6 items-center rounded-full bg-neutral-bg3 px-2.5 text-caption font-semibold text-neutral-fg2">
            {streamLabel}
          </span>
        ) : null}
      </div>
      <ProgressBar
        className="mt-3"
        value={typeof percent === "number" ? percent : Math.max(0, currentIndex) * 14}
        max={100}
        aria-label={stepText}
      />
      <ol className="mt-4 grid gap-x-4 gap-y-2 sm:grid-cols-2">
        {KIT_PROGRESS_STEPS.map((step, index) => {
          const done = currentIndex > index;
          const active = currentIndex === index;
          const Icon = done ? Check : active ? LoaderCircle : Circle;
          return (
            <li
              key={step}
              className={cn(
                "flex min-h-6 items-center gap-2 text-body",
                done ? "text-neutral-fg1" : active ? "font-semibold text-neutral-fg1" : "text-neutral-fg3",
              )}
            >
              <Icon
                aria-hidden
                strokeWidth={ICON_STROKE}
                className={cn(
                  "size-[18px] shrink-0",
                  done && "text-status-success-fg",
                  !done && !active && "text-neutral-fg3",
                  active && "animate-spin text-brand-foreground motion-reduce:animate-none",
                )}
              />
              {tRoot(`brandkit.progress.${step}`)}
            </li>
          );
        })}
      </ol>
    </Card>
  );
}
