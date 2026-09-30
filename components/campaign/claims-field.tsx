"use client";

import { useTranslations } from "next-intl";

import { ShieldCheck } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { MessageBar } from "@/components/ui/message-bar";
import { BRIEF_LIMITS, type PrecheckFinding, type PrecheckResult } from "@/lib/types/campaign";
import { cn } from "@/lib/utils";

import { TextListField } from "./text-list-field";
import { useCampaignText } from "./use-campaign-text";

const SEVERITY_STYLE: Record<PrecheckFinding["severity"], string> = {
  BLOCKER: "border-status-danger-border bg-status-danger-bg text-status-danger-fg",
  MAJOR: "border-status-warning-border bg-status-warning-bg text-status-warning-fg",
  MINOR: "border-neutral-stroke2 bg-neutral-bg3 text-neutral-fg2",
  INFO: "border-status-info-border bg-status-info-bg text-brand-subtle-foreground",
};

/** Index of a finding field such as `claims[1]` or `claims.1`; null for field-wide findings. */
function claimIndex(field: string): number | null {
  const match = /^claims(?:\[(\d+)\]|\.(\d+))$/.exec(field);
  if (!match) return null;
  return Number(match[1] ?? match[2]);
}

/** One pre-check finding with rule id, note and fix hint (FR-010, FR-011). */
export function PrecheckFindingRow({
  finding,
  confirmed,
  onConfirm,
  disabled,
}: {
  finding: PrecheckFinding;
  confirmed: boolean;
  onConfirm: (ruleId: string, checked: boolean) => void;
  disabled?: boolean;
}) {
  const t = useTranslations("studio.claims");
  const tUi = useTranslations("findings.ui");
  const { findingNote } = useCampaignText();
  const hint =
    typeof finding.params?.fixHint === "string" ? finding.params.fixHint : null;
  return (
    <div className={cn("flex flex-col gap-1 rounded-sm border px-2.5 py-2 text-caption", SEVERITY_STYLE[finding.severity])}>
      <p className="flex flex-wrap items-center gap-x-2">
        <span className="font-semibold">{tUi(`severity.${finding.severity}`)}</span>
        <span className="font-mono">{finding.ruleId}</span>
      </p>
      <p className="text-body text-neutral-fg1">
        {findingNote(finding.ruleId, finding.messageKey, finding.params)}
      </p>
      {hint ? <p>{t("fixHint", { hint })}</p> : null}
      {finding.severity === "MAJOR" ? (
        <Checkbox
          className="min-h-11"
          checked={confirmed}
          disabled={disabled}
          label={t("confirm", { ruleId: finding.ruleId })}
          onChange={(e) => onConfirm(finding.ruleId, e.target.checked)}
        />
      ) : null}
    </div>
  );
}

/**
 * Claims with the on-demand rules pre-check next to them (FR-010, T044):
 * findings inline under the claim they point at, MAJOR findings need an
 * explicit confirmation before start.
 */
export function ClaimsField({
  claims,
  onChange,
  precheck,
  precheckStale,
  checking,
  checkFailed,
  onCheck,
  confirmed,
  onConfirm,
  disabled = false,
  required = false,
  error,
}: {
  claims: string[];
  onChange: (next: string[]) => void;
  precheck: PrecheckResult | null;
  precheckStale: boolean;
  checking: boolean;
  checkFailed: boolean;
  onCheck: () => void;
  confirmed: string[];
  onConfirm: (ruleId: string, checked: boolean) => void;
  disabled?: boolean;
  required?: boolean;
  error?: string | null;
}) {
  const t = useTranslations("studio.claims");
  const findings = precheck && !precheckStale ? precheck.findings : [];
  const perClaim = (index: number) =>
    findings.filter((f) => claimIndex(f.field) === index);
  const general = findings.filter((f) => claimIndex(f.field) === null);
  const hasClaims = claims.some((c) => c.trim());

  return (
    <div className="flex flex-col gap-2">
      <TextListField
        namespace="studio.claims"
        items={claims}
        onChange={onChange}
        maxItems={BRIEF_LIMITS.claims.maxItems}
        maxLength={BRIEF_LIMITS.claims.maxLength}
        required={required}
        disabled={disabled}
        error={error}
        renderAfterItem={(index) =>
          perClaim(index).map((finding) => (
            <PrecheckFindingRow
              key={`${finding.ruleId}-${index}`}
              finding={finding}
              confirmed={confirmed.includes(finding.ruleId)}
              onConfirm={onConfirm}
              disabled={disabled}
            />
          ))
        }
      />
      {general.map((finding) => (
        <PrecheckFindingRow
          key={`${finding.ruleId}-${finding.field}`}
          finding={finding}
          confirmed={confirmed.includes(finding.ruleId)}
          onConfirm={onConfirm}
          disabled={disabled}
        />
      ))}
      <div className="flex flex-wrap items-center gap-2">
        <Button
          type="button"
          variant="outline"
          className="min-h-11"
          disabled={disabled || checking || !hasClaims}
          onClick={onCheck}
        >
          <ShieldCheck aria-hidden />
          {checking ? t("checking") : t("check")}
        </Button>
        <p className="text-caption text-neutral-fg2" role="status" aria-live="polite">
          {checking
            ? null
            : precheck && precheckStale && hasClaims
              ? t("stale")
              : precheck && !precheckStale && findings.length === 0 && hasClaims
                ? t("clean")
                : null}
        </p>
      </div>
      {checkFailed ? (
        <MessageBar intent="warning">{t("checkError")}</MessageBar>
      ) : null}
    </div>
  );
}
