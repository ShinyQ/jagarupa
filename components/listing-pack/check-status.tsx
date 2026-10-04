"use client";

import { ChevronRight, Info } from "lucide-react";

import type { CheckSeverity, PackCheck } from "@/lib/types/listing-pack";
import { cn } from "@/lib/utils";

import { usePackText } from "./use-pack-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const SEVERITY_TAG: Record<CheckSeverity, string> = {
  BLOCKER: "bg-crimson text-white",
  MAJOR: "bg-warning text-warning-foreground",
  MINOR: "bg-info text-info-foreground",
  INFO: "bg-neutral-fg3 text-neutral-bg1",
};

/** Checks the seller has to act on; pass, not applicable and delegated stay in the details. */
function needsAttention(check: PackCheck): boolean {
  return check.status === "fail";
}

/**
 * Advice label for unverified packs (reused from 008): the channel spec is
 * not yet confirmed in the seller centre, so results are advice only.
 */
export function AdviceLabel() {
  const { t } = usePackText();
  return (
    <div className="flex items-start gap-2 rounded-md border border-status-warning-border bg-status-warning-bg p-2 text-caption text-neutral-fg1">
      <Info aria-hidden strokeWidth={ICON_STROKE} className="mt-0.5 size-4 shrink-0 text-status-warning-fg" />
      <p>
        <span className="font-semibold">{t("channels.advice.label")}</span>
        {". "}
        {t("channels.advice.unverified")}
      </p>
    </div>
  );
}

/**
 * Check status in plain language (message keys only) with rule ids in an
 * expandable details section (FR-047).
 */
export function CheckStatus({ checks, packVerified }: { checks: PackCheck[]; packVerified: boolean }) {
  const { t, checkTitle, checkFix, checkStatus } = usePackText();
  const open = checks.filter(needsAttention);
  const summary =
    checks.length === 0
      ? t("listingPack.checks.none")
      : open.length === 0
        ? t("listingPack.checks.allPass")
        : t("listingPack.checks.issues", { count: open.length });

  return (
    <div className="flex flex-col gap-2">
      <p
        className={cn(
          "text-body font-semibold",
          checks.length > 0 && open.length === 0 ? "text-status-success-fg" : "text-neutral-fg1",
          open.length > 0 && "text-status-warning-fg",
        )}
      >
        {summary}
      </p>
      {!packVerified ? <AdviceLabel /> : null}
      {open.length > 0 ? (
        <ul className="flex flex-col gap-2">
          {open.map((check) => {
            const fix = checkFix(check);
            return (
              <li key={check.ruleId} className="flex items-start gap-2 text-body">
                <span
                  className={cn(
                    "mt-0.5 shrink-0 rounded-full px-2 text-caption font-semibold",
                    SEVERITY_TAG[check.severity],
                  )}
                >
                  {t(`listingPack.checks.severity.${check.severity}`)}
                </span>
                <div className="min-w-0">
                  <p className="text-neutral-fg1">{checkTitle(check)}</p>
                  {fix ? <p className="text-caption text-neutral-fg3">{fix}</p> : null}
                </div>
              </li>
            );
          })}
        </ul>
      ) : null}
      {checks.length > 0 ? (
        <details className="group rounded-md bg-neutral-bg3">
          <summary className="flex min-h-11 cursor-pointer list-none items-center gap-1 rounded-md px-3 text-caption font-semibold text-neutral-fg2 outline-hidden focus-ring hover:bg-neutral-bg4 [&::-webkit-details-marker]:hidden">
            <ChevronRight
              aria-hidden
              strokeWidth={ICON_STROKE}
              className="size-4 transition-transform duration-150 ease-jr group-open:rotate-90 motion-reduce:transition-none"
            />
            {t("listingPack.checks.details")}
          </summary>
          <ul className="flex flex-col divide-y divide-neutral-stroke2 border-t border-neutral-stroke2 bg-card">
            {checks.map((check) => (
              <li key={check.ruleId} className="flex flex-wrap items-baseline gap-x-2 px-3 py-2 text-caption">
                <span className="font-mono text-neutral-fg1">{check.ruleId}</span>
                <span className="text-neutral-fg2">{checkStatus(check)}</span>
                <span className="text-neutral-fg3">{t(`listingPack.checks.severity.${check.severity}`)}</span>
                <span className="basis-full text-neutral-fg3">{checkTitle(check)}</span>
              </li>
            ))}
          </ul>
        </details>
      ) : null}
    </div>
  );
}
