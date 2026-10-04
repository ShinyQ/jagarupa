import { useTranslations } from "next-intl";

import { HEALTH_SMALL_N } from "@/lib/types/health";
import { cn } from "@/lib/utils";

/**
 * "Collecting data" progress for a rate that has fewer than the minimum
 * data points (FR-013): a small meter toward the minimum and how many more
 * promos it takes. `onBlock` styles it for a colored tile.
 */
export function CollectingMeter({
  n,
  message,
  onBlock = false,
  className,
}: {
  n: number;
  /** Override for the "make N more promos" line; receives the count left. */
  message?: (left: number) => string;
  onBlock?: boolean;
  className?: string;
}) {
  const t = useTranslations("health.collecting");
  const have = Math.max(0, Math.min(n, HEALTH_SMALL_N));
  const left = HEALTH_SMALL_N - have;
  return (
    <div className={cn("flex flex-col gap-1.5", className)}>
      <div
        role="progressbar"
        aria-label={t("progress", { n: have, min: HEALTH_SMALL_N })}
        aria-valuemin={0}
        aria-valuemax={HEALTH_SMALL_N}
        aria-valuenow={have}
        className={cn(
          "h-1.5 w-full max-w-40 overflow-hidden rounded-full",
          onBlock ? "bg-neutral-fg1/10" : "bg-neutral-bg4",
        )}
      >
        <div
          className="h-full rounded-full bg-teal-500"
          style={{ width: `${(have / HEALTH_SMALL_N) * 100}%` }}
        />
      </div>
      <p className="text-caption text-neutral-fg2">
        {message ? message(left) : t("more", { count: left })}
      </p>
    </div>
  );
}
