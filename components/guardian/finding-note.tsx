"use client";

import { useTranslations } from "next-intl";

import { BookOpen, CircleAlert, Info, OctagonX, TriangleAlert } from "lucide-react";

import { PlaybookCitationChip } from "@/components/rules/playbook-citation-chip";
import { hasArgs } from "@/lib/i18n/message-args";
import type { GuardianFinding, GuardianSeverity } from "@/lib/types/guardian";
import { cn } from "@/lib/utils";

import type { DisplayFinding } from "./guardian-model";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

type Translator = ReturnType<typeof useTranslations>;

export const SEVERITY_ICON: Record<GuardianSeverity, typeof Info> = {
  BLOCKER: OctagonX,
  MAJOR: TriangleAlert,
  MINOR: CircleAlert,
  INFO: Info,
};

/** Outline and tag tokens per severity; always paired with an icon and text (never color only). */
export const SEVERITY_STYLE: Record<GuardianSeverity, { border: string; tag: string; text: string }> = {
  BLOCKER: {
    border: "border-status-danger-strong",
    tag: "bg-crimson text-white",
    text: "text-status-danger-fg",
  },
  MAJOR: {
    border: "border-status-danger-strong",
    tag: "bg-crimson text-white",
    text: "text-status-danger-fg",
  },
  MINOR: {
    border: "border-status-warning-strong",
    tag: "bg-warning text-warning-foreground",
    text: "text-status-warning-fg",
  },
  INFO: {
    border: "border-neutral-fg3",
    tag: "bg-neutral-fg3 text-neutral-bg1",
    text: "text-neutral-fg2",
  },
};

const FINDING_ID = /^[A-Za-z][A-Za-z0-9_-]{1,40}$/;
const MESSAGE_KEY = /^[a-z][a-zA-Z0-9_.-]{2,127}$/;

function isMessage(t: Translator, key: string): boolean {
  if (!MESSAGE_KEY.test(key) || !t.has(key)) return false;
  try {
    return typeof t.raw(key) === "string";
  } catch {
    return false;
  }
}

/**
 * Seller copy for Guardian findings (FR-054): the finding's message key, then
 * `guardian.rules.<ruleId>.seller`, then the 006 `findings.<ruleId>` note,
 * then a generic note. Model evidence text and model fix hints are never shown
 * (the result shows a generic plain fix line per finding kind instead).
 * Numbers are rounded; the ICU message formats them for the active locale.
 */
export function useGuardianText() {
  const t = useTranslations();

  function params(finding: GuardianFinding): Record<string, string | number> {
    const out: Record<string, string | number> = {};
    for (const [key, value] of Object.entries(finding.params ?? {})) {
      if (typeof value === "number") {
        out[key] = Math.round(value * 100) / 100;
      } else if (typeof value === "boolean") {
        out[key] = String(value);
      } else if (key === "gate" && isMessage(t, `guardian.gateKinds.${value}`)) {
        out[key] = t(`guardian.gateKinds.${value}`);
      } else {
        out[key] = value.slice(0, 40);
      }
    }
    return out;
  }

  function note(finding: GuardianFinding): string {
    const byRule = FINDING_ID.test(finding.ruleId) ? finding.ruleId : null;
    const candidates = [
      finding.messageKey,
      byRule ? `guardian.rules.${byRule}.seller` : null,
      byRule ? `findings.${byRule}` : null,
    ];
    const values = params(finding);
    for (const key of candidates) {
      if (!key || !isMessage(t, key) || !hasArgs(String(t.raw(key)), values)) continue;
      try {
        return t(key, values);
      } catch {
        // Missing ICU argument: try the next key.
      }
    }
    return t("findings.generic");
  }

  function severity(value: GuardianSeverity): string {
    return t(`guardian.detail.severity.${value}`);
  }

  return { t, note, severity };
}

/** 008 "Panduan JagaRupa" chips; kept outside the note button (no nested interactive). */
function PlaybookRow({ finding }: { finding: GuardianFinding }) {
  const t = useTranslations("playbook");
  const citations = (finding.playbookCitations ?? []).slice(0, 3);
  if (citations.length === 0) return null;
  return (
    <div className="flex flex-wrap items-center gap-1 pl-2.5 text-caption text-neutral-fg2">
      <BookOpen aria-hidden strokeWidth={ICON_STROKE} className="size-3.5 text-brand-foreground" />
      <span>{t("guide")}</span>
      {citations.map((citation, index) => (
        <PlaybookCitationChip key={`${citation.refId}-${index}`} n={index + 1} citation={citation} />
      ))}
    </div>
  );
}

/**
 * One numbered note (FR-053, US5 scenario 1): number tag, severity icon and
 * text, the friendly explanation. Pressing it highlights the matching
 * red-pen outline; notes without a region say so.
 */
export function FindingNote({
  item,
  active,
  onSelect,
  hint,
}: {
  item: DisplayFinding;
  active: boolean;
  onSelect?: (n: number) => void;
  /** One plain line on how to fix it (017 result). */
  hint?: string;
}) {
  const { t, note, severity } = useGuardianText();
  const { finding, n } = item;
  const Icon = SEVERITY_ICON[finding.severity];
  const style = SEVERITY_STYLE[finding.severity];
  const hasRegion = item.region !== null;
  const blocker = finding.severity === "BLOCKER";

  const body = (
    <>
      <span
        aria-hidden
        className={cn(
          "mt-0.5 flex size-6 shrink-0 items-center justify-center rounded-full font-mono text-caption font-semibold",
          style.tag,
        )}
      >
        {n}
      </span>
      <span className="flex min-w-0 flex-1 flex-col gap-0.5 text-left">
        <span className="text-body text-neutral-fg1">{note(finding)}</span>
        {hint ? <span className="text-caption text-neutral-fg2">{hint}</span> : null}
        <span className="flex flex-wrap items-center gap-x-2 text-caption">
          <span className={cn("inline-flex items-center gap-1 font-semibold", style.text)}>
            <Icon aria-hidden strokeWidth={ICON_STROKE} className="size-3.5" />
            {severity(finding.severity)}
          </span>
          {!hasRegion ? <span className="text-neutral-fg3">{t("guardian.report.noRegion")}</span> : null}
        </span>
      </span>
    </>
  );

  const frame = cn(
    "flex w-full items-start gap-3 rounded-md border px-3 py-2.5",
    blocker ? "border-status-danger-strong bg-card" : "border-transparent bg-neutral-bg3",
    active && "border-primary bg-brand-subtle",
  );

  const element =
    !hasRegion || !onSelect ? (
      <div className={frame}>{body}</div>
    ) : (
      <button
        type="button"
        aria-pressed={active}
        aria-label={`${t("guardian.report.highlight", { n })}: ${note(finding)} (${severity(finding.severity)})`}
        onClick={() => onSelect(n)}
        className={cn(
          frame,
          "min-h-11 cursor-pointer outline-hidden focus-ring hover:bg-neutral-bg4 active:bg-neutral-bg5 transition-colors duration-150 ease-jr motion-reduce:transition-none",
        )}
      >
        {body}
      </button>
    );
  if (!finding.playbookCitations?.length) return element;
  return (
    <div className="flex flex-col gap-1">
      {element}
      <PlaybookRow finding={finding} />
    </div>
  );
}
