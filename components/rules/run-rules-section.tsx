"use client";

import { useCallback, useEffect, useState } from "react";

import dynamic from "next/dynamic";

import { ChevronRight } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";

import { Badge } from "@/components/ui/badge";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { confirmFinding } from "@/lib/actions/rules/confirmFinding";
import { getRunRules } from "@/lib/actions/rules/getRunRules";
import { localizeError } from "@/lib/i18n/error-message";
import type { RuleFinding, RunRules } from "@/lib/types/rules";

import { AdviceLabel } from "./advice-label";
import type { ConfirmChoice } from "./confirm-major-sheet";
import { FindingCard } from "./finding-card";
import { FindingGroups, groupFindings, type RuleGroup } from "./finding-groups";
import { useRulesText } from "./use-rules-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const ConfirmMajorSheet = dynamic(() =>
  import("./confirm-major-sheet").then((m) => m.ConfirmMajorSheet),
);

/**
 * "Perlu konfirmasi" on the seller run result (008 US5, T048): open MAJOR
 * findings of the run with the confirm sheet (recorded now, status `final`),
 * the recorded confirmations, and every rule finding of the run.
 */
export function RunRulesSection({
  runId,
  canConfirm,
  demo,
}: {
  runId: string;
  canConfirm: boolean;
  demo: boolean;
}) {
  const { t, reasonLabel } = useRulesText();
  const te = useTranslations("errors");
  const format = useFormatter();
  const [data, setData] = useState<RunRules | null>(null);
  const [loadError, setLoadError] = useState(false);
  const [sheet, setSheet] = useState<RuleGroup | null>(null);
  const [sheetOpen, setSheetOpen] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<ActionErrorPayload | null>(
    null,
  );

  const load = useCallback(async () => {
    const result = await getRunRules(runId);
    if (result.ok) {
      setData(result.data);
      setLoadError(false);
    } else if (result.error.code !== "NOT_FOUND") {
      setLoadError(true);
    }
  }, [runId]);

  useEffect(() => {
    let cancelled = false;
    void getRunRules(runId).then((result) => {
      if (cancelled) return;
      if (result.ok) setData(result.data);
      else if (result.error.code !== "NOT_FOUND") setLoadError(true);
    });
    return () => {
      cancelled = true;
    };
  }, [runId]);

  async function submit(choice: ConfirmChoice) {
    if (!sheet) return;
    setSubmitting(true);
    setSubmitError(null);
    for (const finding of sheet.findings) {
      if (!finding.fingerprint) continue;
      const result = await confirmFinding(runId, {
        ruleId: finding.ruleId,
        findingFingerprint: finding.fingerprint,
        reasonId: choice.reasonId,
        ...(choice.reasonText ? { reasonText: choice.reasonText } : {}),
      });
      if (!result.ok && result.error.code !== "FINDING_NOT_OPEN") {
        setSubmitError(result.error);
        setSubmitting(false);
        return;
      }
    }
    setSubmitting(false);
    setSheetOpen(false);
    await load();
  }

  if (loadError) {
    return <MessageBar intent="warning">{t("run.loadError")}</MessageBar>;
  }
  if (!data) return null;

  const open = groupFindings(data.openMajor).flatMap((g) => g.rules);
  const all = [
    ...new Map(
      data.findings.map(
        ({ finding }) => [finding.fingerprint, finding] as const,
      ),
    ).values(),
  ] as RuleFinding[];
  if (open.length === 0 && data.confirmations.length === 0 && all.length === 0)
    return null;

  return (
    <section
      aria-labelledby="run-rules-title"
      className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4 md:p-5"
    >
      <div className="flex flex-col gap-1">
        <h2 id="run-rules-title" className="text-title3 text-neutral-fg1">
          {t("run.title")}
        </h2>
        <p className="text-caption text-neutral-fg3">{t("run.description")}</p>
        {data.adviceLabel !== false ? <AdviceLabel withHint /> : null}
      </div>

      {open.length === 0 ? (
        <p className="text-body text-neutral-fg2">{t("run.none")}</p>
      ) : null}
      {open.length > 0 && !canConfirm ? (
        <p className="text-caption text-neutral-fg3">
          {demo ? t("run.demoNote") : t("run.noPermission")}
        </p>
      ) : null}
      {open.map((group) => (
        <FindingCard
          key={group.ruleId}
          findings={group.findings}
          onConfirm={
            canConfirm
              ? () => {
                  setSubmitError(null);
                  setSheet(group);
                  setSheetOpen(true);
                }
              : undefined
          }
        />
      ))}

      {data.confirmations.length > 0 ? (
        <div className="flex flex-col gap-2">
          <h3 className="text-subtitle text-neutral-fg1">
            {t("run.confirmationsTitle")}
          </h3>
          <ul className="flex flex-col gap-2">
            {data.confirmations.map((c) => (
              <li
                key={c.confirmationId}
                className="flex flex-col gap-1 rounded-md border border-neutral-stroke2 px-3 py-2.5"
              >
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full border border-neutral-stroke2 px-2 py-0.5 font-mono text-caption text-neutral-fg2">
                    {t("finding.ruleChip", { ruleId: c.ruleId })}
                  </span>
                  <Badge appearance="tint" color="success" size="sm">
                    {t("run.statusFinal")}
                  </Badge>
                  <span className="text-caption text-neutral-fg3">
                    {t(`run.stage.${c.stage}`)}
                  </span>
                </div>
                <p className="text-body text-neutral-fg1">
                  {t("finding.confirmedReason", {
                    reason: c.reasonText ?? reasonLabel(c.reasonId),
                  })}
                </p>
                <p className="text-caption text-neutral-fg3">
                  {t("run.confirmedAt", {
                    date: format.dateTime(new Date(c.confirmedAt), {
                      dateStyle: "medium",
                      timeStyle: "short",
                      timeZone: "Asia/Jakarta",
                    }),
                  })}
                </p>
              </li>
            ))}
          </ul>
        </div>
      ) : null}

      {all.length > 0 ? (
        <details className="group">
          <summary className="inline-flex min-h-11 cursor-pointer list-none items-center gap-1 rounded-md text-body font-semibold text-neutral-fg1 focus-ring [&::-webkit-details-marker]:hidden">
            <ChevronRight
              aria-hidden
              strokeWidth={ICON_STROKE}
              className="size-4 transition-transform duration-150 ease-jr group-open:rotate-90 motion-reduce:transition-none"
            />
            {t("run.findingsTitle")}
            <span className="font-normal text-neutral-fg3">
              {t("groups.count", { count: all.length })}
            </span>
          </summary>
          <FindingGroups findings={all} showAdvice={false} className="mt-2" />
        </details>
      ) : null}

      {sheet ? (
        <ConfirmMajorSheet
          open={sheetOpen}
          onOpenChange={setSheetOpen}
          finding={sheet.findings[0] ?? null}
          mode="run"
          submitting={submitting}
          error={submitError ? localizeError(te, submitError) : null}
          onSubmit={(choice) => void submit(choice)}
        />
      ) : null}
    </section>
  );
}
