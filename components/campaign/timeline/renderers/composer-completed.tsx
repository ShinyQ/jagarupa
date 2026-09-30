"use client";

import { useTranslations } from "next-intl";

import type { RunEvent } from "@/lib/actions/runs/runs.types";
import type { ComposerCompletedData } from "@/lib/types/listing-pack";

/** `composer.completed` (009 R20): counts of composed, missing and blocked channel files. */
export function ComposerCompletedEvent({ event }: { event: RunEvent }) {
  const t = useTranslations("composer");
  const data = event.data as unknown as ComposerCompletedData;
  const meta = [t("catalog", { version: data.catalogVersion })];
  if (data.attempt && data.attempt > 1) meta.push(t("attempt", { attempt: data.attempt }));
  return (
    <div>
      <p className="font-semibold">
        {t("completed", {
          composed: data.composed ?? 0,
          missing: data.missing ?? 0,
          blocked: data.blocked ?? 0,
        })}
      </p>
      <p className="text-caption text-neutral-fg3">{meta.join(" \u00b7 ")}</p>
    </div>
  );
}
