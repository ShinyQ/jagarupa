"use client";

import { cn } from "@/lib/utils";

const BARS = 12;

/** Live input level (flat bars, brand fill); hidden from screen readers. */
export function LevelMeter({ level, className }: { level: number; className?: string }) {
  const lit = Math.round(Math.max(0, Math.min(1, level)) * BARS);
  return (
    <div aria-hidden className={cn("flex h-6 items-end gap-0.5", className)}>
      {Array.from({ length: BARS }, (_, i) => (
        <span
          key={i}
          className={cn(
            "w-1.5 rounded-sm",
            i < lit ? "bg-primary" : "bg-neutral-bg3",
          )}
          style={{ height: `${30 + (i / BARS) * 70}%` }}
        />
      ))}
    </div>
  );
}
