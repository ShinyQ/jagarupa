"use client";

import { useTranslations } from "next-intl";

import type { Region, Severity } from "@/lib/types/campaign";
import { cn } from "@/lib/utils";

import { useCampaignText } from "./use-campaign-text";

export type OverlayFinding = {
  ruleId: string;
  severity: Severity;
  messageKey?: string;
  params?: Record<string, string | number | boolean>;
  region?: Region;
};

export const SEVERITY_OUTLINE: Record<Severity, string> = {
  BLOCKER: "border-status-danger-strong",
  MAJOR: "border-status-warning-strong",
  MINOR: "border-brand-foreground",
  INFO: "border-neutral-fg3",
};

export const SEVERITY_TAG: Record<Severity, string> = {
  BLOCKER: "bg-status-danger-strong text-white",
  MAJOR: "bg-status-warning-strong text-white",
  MINOR: "bg-primary text-primary-foreground",
  INFO: "bg-neutral-fg3 text-neutral-bg1",
};

function clamp(value: number): number {
  return Math.min(1, Math.max(0, value));
}

/** Findings with a usable normalized region, numbered like the findings list. */
export function withRegions(findings: OverlayFinding[]) {
  return findings
    .map((finding, index) => ({ finding, n: index + 1 }))
    .filter(({ finding }) => {
      const r = finding.region;
      return Array.isArray(r) && r.length === 4 && r.every((v) => typeof v === "number") && r[2] > 0 && r[3] > 0;
    });
}

/**
 * Red-pen marks over a candidate (FR-060, R15): one solid 2px outline per
 * finding region (normalized `[x, y, w, h]`), numbered to match the list. No
 * glow, no fill; pointer-transparent so the image stays tappable.
 */
export function FindingOverlay({ findings }: { findings: OverlayFinding[] }) {
  const t = useTranslations("findings.ui");
  const { findingNote } = useCampaignText();
  const marks = withRegions(findings);
  if (marks.length === 0) return null;
  return (
    <div className="pointer-events-none absolute inset-0" role="list">
      {marks.map(({ finding, n }) => {
        const [x, y, w, h] = finding.region as Region;
        const left = clamp(x);
        const top = clamp(y);
        return (
          <div
            key={`${finding.ruleId}-${n}`}
            role="listitem"
            aria-label={t("overlayLabel", {
              n,
              note: findingNote(finding.ruleId, finding.messageKey, finding.params),
            })}
            className={cn("absolute rounded-[2px] border-2", SEVERITY_OUTLINE[finding.severity])}
            style={{
              left: `${left * 100}%`,
              top: `${top * 100}%`,
              width: `${Math.min(clamp(w), 1 - left) * 100}%`,
              height: `${Math.min(clamp(h), 1 - top) * 100}%`,
            }}
          >
            <span
              aria-hidden
              className={cn(
                "absolute -top-[2px] -left-[2px] flex h-5 min-w-5 items-center justify-center px-1 font-mono text-caption font-semibold",
                SEVERITY_TAG[finding.severity],
              )}
            >
              {n}
            </span>
          </div>
        );
      })}
    </div>
  );
}
