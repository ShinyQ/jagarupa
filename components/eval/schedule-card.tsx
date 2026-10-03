"use client";

import { useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";

import { Pause, Play } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { setEvalSchedule } from "@/lib/actions/ops-eval/set-schedule";
import { localizeError } from "@/lib/i18n/error-message";
import { formatDateTime } from "@/lib/i18n/format";
import type { EvalSchedule } from "@/lib/types/eval";

import { useAppLocale } from "./use-app-locale";

/** Weekly schedule state with pause and resume (FR-010). */
export function ScheduleCard({ schedule }: { schedule: EvalSchedule }) {
  const t = useTranslations("eval");
  const te = useTranslations("errors");
  const locale = useAppLocale();
  const router = useRouter();
  const [current, setCurrent] = useState(schedule);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  function toggle() {
    setError(null);
    startTransition(async () => {
      const res = await setEvalSchedule(!current.paused);
      if (!res.ok) {
        setError(res.error);
        return;
      }
      setCurrent(res.data);
      router.refresh();
    });
  }

  const rows: Array<[string, string]> = [
    [t("schedule.cron"), current.cron],
    [t("schedule.timezone"), current.timezone],
    [
      t("schedule.next"),
      current.nextAt && !current.paused
        ? formatDateTime(current.nextAt, locale)
        : t("common.noValue"),
    ],
  ];

  return (
    <Card>
      <div className="p-4 md:p-5">
        <div className="flex items-center justify-between gap-3">
          <h2 className="text-subtitle text-neutral-fg1">
            {t("schedule.title")}
          </h2>
          <Badge appearance="tint" color={current.paused ? "warning" : "success"} dot>
            {current.paused ? t("schedule.paused") : t("schedule.active")}
          </Badge>
        </div>
        <dl className="mt-3 flex flex-col divide-y divide-neutral-stroke2">
          {rows.map(([label, value]) => (
            <div key={label} className="flex min-h-9 items-center justify-between gap-3 py-1.5">
              <dt className="text-[14px] leading-5 text-neutral-fg2">{label}</dt>
              <dd className="min-w-0 truncate text-right font-mono text-[13px] leading-5 text-neutral-fg1">
                {value}
              </dd>
            </div>
          ))}
        </dl>
        {error ? (
          <MessageBar intent="error" className="mt-3">
            {localizeError(te, error)}
          </MessageBar>
        ) : null}
        <Button
          type="button"
          variant="outline"
          className="mt-3 w-full"
          disabled={pending}
          onClick={toggle}
        >
          {current.paused ? <Play aria-hidden /> : <Pause aria-hidden />}
          {pending
            ? t("schedule.saving")
            : current.paused
              ? t("schedule.resume")
              : t("schedule.pause")}
        </Button>
      </div>
    </Card>
  );
}
