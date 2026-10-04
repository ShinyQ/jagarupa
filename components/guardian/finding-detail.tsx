"use client";

import { type ReactNode, useId, useState } from "react";

import { useFormatter, useTranslations } from "next-intl";

import { ChevronDown } from "lucide-react";

import { Badge, type BadgeColor } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import type {
  GateResultValue,
  GuardianReport,
  GuardianReportVerdict,
  GuardianVerdictValue,
} from "@/lib/types/guardian";
import { cn } from "@/lib/utils";

import type { DisplayFinding } from "./guardian-model";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const GATE_COLOR: Record<GateResultValue, BadgeColor> = {
  pass: "success",
  fail: "danger",
  not_applicable: "neutral",
  not_evaluated: "warning",
  delegated: "informative",
};

const VERDICT_COLOR: Record<GuardianVerdictValue, BadgeColor> = {
  pass: "success",
  refine: "warning",
  fail: "danger",
  not_evaluated: "neutral",
};

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="flex flex-col gap-1.5">
      <h4 className="text-caption font-semibold text-neutral-fg2">{title}</h4>
      {children}
    </section>
  );
}

function VerdictLine({ verdict }: { verdict: GuardianReportVerdict }) {
  const t = useTranslations("guardian.detail");
  return (
    <span className="flex flex-wrap items-center gap-x-2 gap-y-1">
      <span className="text-body text-neutral-fg1">
        {verdict.stage === "final" ? t("stage.final") : t("stage.in_loop", { loop: verdict.loop + 1 })}
        {verdict.attempt > 1 ? `, ${t("attempt", { attempt: verdict.attempt })}` : null}
      </span>
      <Badge appearance="tint" color={VERDICT_COLOR[verdict.verdict]}>
        {t(`verdict.${verdict.verdict}`)}
      </Badge>
      {typeof verdict.score === "number" ? (
        <span className="text-caption text-neutral-fg2 tabular-nums">{t("overallScore", { score: verdict.score })}</span>
      ) : null}
      {typeof verdict.slopScore === "number" ? (
        <span className="text-caption text-neutral-fg2 tabular-nums">{t("slopScore", { score: verdict.slopScore })}</span>
      ) : null}
      <span className="text-caption text-neutral-fg3">{t(`judge.${verdict.judge}`)}</span>
    </span>
  );
}

/**
 * "Detail" toggle (FR-056): hidden by default. Reveals rule ids per numbered
 * finding, criterion scores (brand and slop), hard gate results (including
 * `delegated` and `not_evaluated` as such), judges, rubric, pack and
 * calibration versions, and the check history of the run.
 */
export function FindingDetail({
  report,
  shown,
  items,
}: {
  report: GuardianReport;
  shown: GuardianReportVerdict | null;
  items: DisplayFinding[];
}) {
  const t = useTranslations("guardian.detail");
  const format = useFormatter();
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const calibration = report.summary?.calibrationStatus;
  const versions = shown?.versions;

  return (
    <div className="flex flex-col gap-3">
      <Button
        type="button"
        variant="outline"
        className="min-h-11 self-start"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((v) => !v)}
      >
        {open ? t("hide") : t("toggle")}
        <ChevronDown
          aria-hidden
          strokeWidth={ICON_STROKE}
          className={cn("transition-transform duration-150 ease-jr motion-reduce:transition-none", open && "rotate-180")}
        />
      </Button>
      {open ? (
        <div id={panelId} className="flex flex-col gap-4 rounded-md bg-neutral-bg3 p-4">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="text-body font-semibold text-neutral-fg1">{t("title")}</h3>
            {calibration ? (
              <Badge appearance="outline" color={calibration === "uncalibrated" ? "warning" : "neutral"}>
                {t(`calibration.${calibration}`)}
              </Badge>
            ) : null}
            {report.summary ? (
              <span className="text-caption text-neutral-fg3">{t("loops", { used: report.summary.loopsUsed })}</span>
            ) : null}
          </div>

          {shown ? (
            <>
              <VerdictLine verdict={shown} />
              {shown.borderline ? <p className="text-caption text-neutral-fg3">{t("borderline")}</p> : null}
            </>
          ) : (
            <p className="text-caption text-neutral-fg3">{t("none")}</p>
          )}

          {items.length > 0 ? (
            <Section title={t("ruleIds")}>
              <ul className="flex flex-col gap-1">
                {items.map((item) => (
                  <li key={item.n} className="flex flex-wrap gap-x-2 text-caption text-neutral-fg2">
                    <span className="font-mono tabular-nums">#{item.n}</span>
                    <span className="font-mono">{item.finding.ruleId}</span>
                    {item.finding.checkId && item.finding.checkId !== item.finding.ruleId ? (
                      <span className="font-mono text-neutral-fg3">{item.finding.checkId}</span>
                    ) : null}
                    <span>{t(`severity.${item.finding.severity}`)}</span>
                  </li>
                ))}
              </ul>
            </Section>
          ) : null}

          {shown?.criteria && shown.criteria.length > 0 ? (
            <Section title={t("criteria")}>
              <ul className="flex flex-col gap-1">
                {shown.criteria.map((c) => (
                  <li
                    key={`${c.rubric}-${c.criterionId}`}
                    className="flex flex-wrap items-baseline justify-between gap-x-3 border-b border-neutral-stroke2 pb-1 text-caption last:border-b-0"
                  >
                    <span className="flex min-w-0 flex-wrap gap-x-2">
                      <span className="text-neutral-fg3">{t(`rubric.${c.rubric}`)}</span>
                      <span className="font-mono text-neutral-fg1">{c.criterionId}</span>
                    </span>
                    <span className="flex gap-x-2 text-neutral-fg2 tabular-nums">
                      {!c.applicable || typeof c.score !== "number"
                        ? t("criterionNotApplicable")
                        : t("criterionScore", {
                            score: format.number(c.score, { maximumFractionDigits: 1 }),
                          })}
                      {typeof c.weight === "number" ? <span className="text-neutral-fg3">{`${t("weight")} ${c.weight}`}</span> : null}
                      {c.minMet === false ? <span className="text-status-danger-fg">{t("minNotMet")}</span> : null}
                    </span>
                  </li>
                ))}
              </ul>
            </Section>
          ) : null}

          {shown?.hardGates && shown.hardGates.length > 0 ? (
            <Section title={t("gates")}>
              <ul className="flex flex-wrap gap-1.5">
                {shown.hardGates.map((g) => (
                  <li key={g.gateId}>
                    <Badge appearance="tint" color={GATE_COLOR[g.result]} className="gap-1">
                      <span className="font-mono">{g.gateId}</span>
                      <span>{t(`gateResult.${g.result}`)}</span>
                    </Badge>
                  </li>
                ))}
              </ul>
            </Section>
          ) : null}

          {shown?.judges && shown.judges.length > 0 ? (
            <Section title={t("judges")}>
              <ul className="flex flex-col gap-1 text-caption text-neutral-fg2">
                {shown.judges.map((j) => (
                  <li key={j.role} className="flex flex-wrap gap-x-2">
                    <span className="text-neutral-fg1">{t(`judge.${j.role}`)}</span>
                    <span>{t(`judgeStatus.${j.status}`)}</span>
                    {j.model ? <span className="font-mono">{j.model}</span> : null}
                    {j.effort ? <span className="font-mono">{j.effort}</span> : null}
                    {typeof j.latencyMs === "number" ? (
                      <span className="tabular-nums">
                        {t("latency", { seconds: format.number(j.latencyMs / 1000, { maximumFractionDigits: 1 }) })}
                      </span>
                    ) : null}
                  </li>
                ))}
              </ul>
            </Section>
          ) : null}

          {versions ? (
            <Section title={t("versions")}>
              <ul className="flex flex-col gap-0.5 font-mono text-caption text-neutral-fg2">
                {versions.rubricId || versions.rubricVersion ? (
                  <li>{t("rubricVersion", { id: versions.rubricId ?? "-", version: versions.rubricVersion ?? "-" })}</li>
                ) : null}
                {versions.slopVersion ? <li>{t("slopVersion", { version: versions.slopVersion })}</li> : null}
                {versions.calibrationVersion ? (
                  <li>{t("calibrationVersion", { version: versions.calibrationVersion })}</li>
                ) : null}
                {versions.gatesVersion ? <li>{t("gatesVersion", { version: versions.gatesVersion })}</li> : null}
                {(versions.packs ?? []).map((p) => (
                  <li key={p.packId}>{t("pack", { packId: p.packId, version: p.version })}</li>
                ))}
              </ul>
            </Section>
          ) : null}

          {report.verdicts.length > 1 ? (
            <Section title={t("history")}>
              <ol className="flex flex-col gap-1.5">
                {report.verdicts.map((v) => (
                  <li key={v.verdictId}>
                    <VerdictLine verdict={v} />
                  </li>
                ))}
              </ol>
            </Section>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}
