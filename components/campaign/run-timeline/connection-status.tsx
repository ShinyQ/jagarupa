"use client";

import { useTranslations } from "next-intl";

import { Loader2, Wifi } from "lucide-react";

import type { RunStreamStatus } from "@/lib/hooks/use-run-events";
import { cn } from "@/lib/utils";

/**
 * Stream state from `use-run-events` (FR-061): "Menyambung ulang" while the
 * browser resumes with the last event id; the hook dedupes by seq and
 * rebuilds from seq 0 after a reload.
 */
export function ConnectionStatus({
  status,
  className,
}: {
  status: RunStreamStatus;
  className?: string;
}) {
  const t = useTranslations("timeline");
  if (status === "error") return null;
  const reconnecting = status === "reconnecting" || status === "connecting";
  const label =
    status === "live"
      ? t("live")
      : status === "connecting"
        ? t("connecting")
        : status === "reconnecting"
          ? t("reconnecting")
          : t("closed");
  return (
    <span
      role="status"
      aria-live="polite"
      className={cn(
        "inline-flex items-center gap-1 text-caption",
        reconnecting ? "text-status-warning-fg" : "text-neutral-fg3",
        className,
      )}
    >
      {reconnecting ? (
        <Loader2 aria-hidden strokeWidth={1.5} className="size-3.5 animate-spin motion-reduce:animate-none" />
      ) : (
        <Wifi aria-hidden strokeWidth={1.5} className="size-3.5" />
      )}
      {label}
    </span>
  );
}
