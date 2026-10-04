import { Info } from "lucide-react";
import { useTranslations } from "next-intl";

import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { cn } from "@/lib/utils";

export type LibraryLimitsSummary = {
  activeAssets: number;
  maxActiveAssets: number;
  ingested30Days: number;
  maxIngestPer30Days: number;
};

/**
 * Library quota for the page header meta: a small meter from `sm`, and an
 * info button on phones that reveals the full sentence (no JS: `<details>`).
 */
export function QuotaMeter({
  limits,
  mobile = "icon",
}: {
  limits: LibraryLimitsSummary;
  /** Phones: an info button with the full sentence, or nothing. */
  mobile?: "icon" | "none";
}) {
  const t = useTranslations("library");
  const full = t("limits", {
    active: limits.activeAssets,
    max: limits.maxActiveAssets,
    ingested: limits.ingested30Days,
    maxIngest: limits.maxIngestPer30Days,
  });
  const ratio =
    limits.maxActiveAssets > 0
      ? Math.min(1, limits.activeAssets / limits.maxActiveAssets)
      : 0;
  const tight = ratio >= 0.9;

  return (
    <>
      <span
        title={full}
        className="hidden items-center gap-2 text-caption text-neutral-fg3 tabular-nums sm:inline-flex"
      >
        <span
          role="meter"
          aria-label={t("limitsLabel")}
          aria-valuemin={0}
          aria-valuemax={limits.maxActiveAssets}
          aria-valuenow={limits.activeAssets}
          aria-valuetext={full}
          className="relative h-1.5 w-20 overflow-hidden rounded-full bg-neutral-bg4"
        >
          <span
            className={cn(
              "absolute inset-y-0 left-0 rounded-full",
              tight ? "bg-status-warning-fg" : "bg-teal-500",
            )}
            style={{ width: `${Math.max(ratio * 100, ratio > 0 ? 4 : 0)}%` }}
          />
        </span>
        {t("limitsShort", {
          active: limits.activeAssets,
          max: limits.maxActiveAssets,
        })}
      </span>
      {mobile === "icon" ? (
        <details className="group relative order-first sm:hidden">
          <summary
            aria-label={t("limitsLabel")}
            className="-my-2 flex size-11 cursor-pointer list-none items-center justify-center rounded-full text-neutral-fg3 outline-hidden focus-ring group-open:text-neutral-fg1 hover:text-neutral-fg1 [&::-webkit-details-marker]:hidden"
          >
            <Info
              aria-hidden
              strokeWidth={ICON_STROKE}
              className="size-[18px]"
            />
          </summary>
          <p className="absolute top-full left-0 z-20 mt-1 w-64 rounded-lg border border-border-strong bg-popover p-3 text-caption text-popover-foreground tabular-nums">
            {full}
          </p>
        </details>
      ) : null}
    </>
  );
}
