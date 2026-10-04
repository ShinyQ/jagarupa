"use client";

import { useEffect, useState } from "react";

import { useTranslations } from "next-intl";

import { Check, Copy } from "lucide-react";

import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { cn } from "@/lib/utils";

/** Small chip with the raw run ID; tapping copies it (for support chats). */
export function RunIdChip({ runId, className }: { runId: string; className?: string }) {
  const t = useTranslations("runs.detail");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    if (!copied) return;
    const timer = setTimeout(() => setCopied(false), 2000);
    return () => clearTimeout(timer);
  }, [copied]);

  async function copy() {
    try {
      await navigator.clipboard.writeText(runId);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  const Icon = copied ? Check : Copy;
  return (
    <button
      type="button"
      onClick={copy}
      title={runId}
      aria-label={t("copyId", { id: runId })}
      className={cn(
        "relative inline-flex h-8 max-w-full items-center gap-1.5 self-start rounded-full bg-neutral-bg3 px-3 text-caption text-neutral-fg2 focus-ring transition-colors duration-150 ease-jr before:absolute before:-inset-y-1.5 before:inset-x-0 before:content-[''] hover:bg-neutral-bg4 hover:text-neutral-fg1 active:bg-neutral-bg5 motion-reduce:transition-none",
        className,
      )}
    >
      <span className="shrink-0 font-semibold">{t("runId")}</span>
      <span className="min-w-0 truncate font-mono">{runId}</span>
      <Icon
        aria-hidden
        strokeWidth={ICON_STROKE}
        className={cn("size-3.5 shrink-0", copied && "text-status-success-fg")}
      />
      <span role="status" aria-live="polite" className="sr-only">
        {copied ? t("copied") : ""}
      </span>
    </button>
  );
}
