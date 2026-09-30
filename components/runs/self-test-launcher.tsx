"use client";

import { useId, useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";

import { Play } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { startSelfTestRun } from "@/lib/actions/runs/runs.actions";
import { localizeError } from "@/lib/i18n/error-message";

const DURATIONS = [30, 60, 300, 600] as const;
const INTERVAL_SECONDS = 5;
const NOTE_MAX = 200;

/** Starts a self-test run and opens its timeline (US3). */
export function SelfTestLauncher({ canStart }: { canStart: boolean }) {
  const t = useTranslations("runs.launcher");
  const te = useTranslations("errors");
  const router = useRouter();
  const ids = useId();
  const [duration, setDuration] = useState<number>(DURATIONS[0]);
  const [note, setNote] = useState("");
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  function durationLabel(seconds: number) {
    return seconds < 60
      ? t("seconds", { count: seconds })
      : t("minutes", { count: seconds / 60 });
  }

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    startTransition(async () => {
      const result = await startSelfTestRun({
        durationSeconds: duration,
        intervalSeconds: Math.min(INTERVAL_SECONDS, duration),
        note,
      });
      if (!result.ok) {
        setError(result.error);
        return;
      }
      router.push(`/app/runs/${result.data.runId}`);
    });
  }

  const fieldClass =
    "min-h-11 w-full rounded-sm border border-neutral-stroke1 bg-card px-3 text-body text-neutral-fg1 outline-hidden focus-ring hover:border-border-strong disabled:bg-neutral-bg3";

  return (
    <Card className="p-4 sm:p-5">
      <h2 className="text-subtitle font-semibold text-neutral-fg1">
        {t("title")}
      </h2>
      <p className="mt-1 text-body text-neutral-fg2">{t("description")}</p>
      <form onSubmit={submit} className="mt-4 flex flex-col gap-3">
        <div className="flex flex-col gap-1">
          <label
            htmlFor={`${ids}-duration`}
            className="text-body font-semibold text-neutral-fg1"
          >
            {t("duration")}
          </label>
          <select
            id={`${ids}-duration`}
            value={duration}
            disabled={!canStart || pending}
            onChange={(e) => setDuration(Number(e.target.value))}
            className={fieldClass}
          >
            {DURATIONS.map((seconds) => (
              <option key={seconds} value={seconds}>
                {durationLabel(seconds)}
              </option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label
            htmlFor={`${ids}-note`}
            className="text-body font-semibold text-neutral-fg1"
          >
            {t("note")}
          </label>
          <input
            id={`${ids}-note`}
            type="text"
            value={note}
            maxLength={NOTE_MAX}
            disabled={!canStart || pending}
            placeholder={t("notePlaceholder")}
            onChange={(e) => setNote(e.target.value)}
            className={fieldClass}
          />
        </div>
        {error ? (
          <MessageBar intent="error" layout="multiline" role="alert">
            {localizeError(te, error)}
          </MessageBar>
        ) : null}
        {!canStart ? (
          <MessageBar intent="info">{t("noPermission")}</MessageBar>
        ) : null}
        <Button
          type="submit"
          variant="primary"
          size="lg"
          disabled={!canStart || pending}
          className="min-h-11 w-full sm:w-auto sm:self-start"
        >
          <Play aria-hidden />
          {pending ? t("starting") : t("start")}
        </Button>
      </form>
    </Card>
  );
}
