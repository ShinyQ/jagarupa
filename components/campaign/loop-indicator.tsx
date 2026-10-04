"use client";

import { useTranslations } from "next-intl";

import { cn } from "@/lib/utils";

/** "Putaran n dari cap" with one flat segment per allowed round (FR-060, US4). */
export function LoopIndicator({
  loop,
  cap,
  className,
}: {
  loop: number;
  cap: number;
  className?: string;
}) {
  const t = useTranslations("timeline");
  const safeCap = Math.max(1, Math.min(2, cap));
  const current = Math.max(0, Math.min(safeCap, loop));
  return (
    <span className={cn("inline-flex items-center gap-2", className)}>
      <span aria-hidden className="flex gap-0.5">
        {Array.from({ length: safeCap }, (_, i) => (
          <span
            key={i}
            className={cn(
              "h-1.5 w-6 rounded-full",
              i < current ? "bg-primary" : "bg-neutral-bg4",
            )}
          />
        ))}
      </span>
      <span className="text-caption font-semibold text-neutral-fg2 tabular-nums">
        {t("loop", { n: current, cap: safeCap })}
      </span>
    </span>
  );
}
