"use client";

import { type ReactNode, useEffect, useState } from "react";

import { ExternalLink } from "lucide-react";
import { useFormatter } from "next-intl";

import { badgeVariants } from "@/components/ui/badge";
import { listPackVersions } from "@/lib/actions/rules/listPackVersions";
import type { PackVersionList, RuleView } from "@/lib/types/rules";
import { cn } from "@/lib/utils";

import { AdviceLabel } from "./advice-label";
import { SeverityPill } from "./finding-card";
import { AskRulesButton } from "./playbook-ask-provider";
import { ResponsiveSheet } from "./responsive-sheet";
import { useRulesText } from "./use-rules-text";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const DATE_ONLY = /^\d{4}-\d{2}-\d{2}$/;

function Row({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="flex flex-col gap-0.5 py-2 sm:flex-row sm:gap-4">
      <dt className="w-36 shrink-0 text-caption text-neutral-fg3">{label}</dt>
      <dd className="min-w-0 flex-1 text-body text-neutral-fg1">{children}</dd>
    </div>
  );
}

/**
 * Rule detail (008 US7, T056): explanation-level title, fix hint, sources,
 * how it is checked, effective dates, the pack's version history and a
 * "Tanya aturan" entry. Read only.
 */
export function RuleDetail({
  rule,
  open,
  onOpenChange,
}: {
  rule: RuleView;
  open: boolean;
  onOpenChange: (open: boolean) => void;
}) {
  const { t, pick } = useRulesText();
  const format = useFormatter();
  const [history, setHistory] = useState<{
    packId: string;
    value: PackVersionList | null;
  } | null>(null);
  const [namespace, name] = rule.packId.split("/");

  useEffect(() => {
    if (!open || history?.packId === rule.packId) return;
    let cancelled = false;
    void listPackVersions(namespace ?? "", name ?? "").then((result) => {
      if (!cancelled)
        setHistory({
          packId: rule.packId,
          value: result.ok ? result.data : null,
        });
    });
    return () => {
      cancelled = true;
    };
  }, [open, rule.packId, namespace, name, history?.packId]);

  function date(value: string | undefined): string | null {
    if (!value) return null;
    const parsed = DATE_ONLY.test(value)
      ? new Date(`${value}T00:00:00+07:00`)
      : new Date(value);
    if (Number.isNaN(parsed.getTime())) return null;
    return format.dateTime(parsed, {
      day: "numeric",
      month: "short",
      year: "numeric",
      timeZone: "Asia/Jakarta",
    });
  }

  const from = date(rule.effectiveFrom);
  const to = date(rule.effectiveTo);
  const versions = history?.packId === rule.packId ? history.value : undefined;

  return (
    <ResponsiveSheet
      open={open}
      onOpenChange={onOpenChange}
      size="lg"
      title={pick(rule.title)}
      closeLabel={t("views.detail.close")}
      headerExtra={
        <div className="flex flex-wrap items-center gap-2 text-caption">
          <SeverityPill
            severity={rule.severity}
            label={t(`severity.${rule.severity}`)}
          />
          <span
            className={badgeVariants({
              appearance: "outline",
              color: "neutral",
            })}
          >
            {t(`views.status.${rule.status}`)}
          </span>
          <span className="rounded-full border border-neutral-stroke2 px-2 py-0.5 font-mono text-neutral-fg2">
            {t("finding.ruleChip", { ruleId: rule.ruleId })}
          </span>
          {!rule.verified ? <AdviceLabel /> : null}
        </div>
      }
      footer={
        <span onClickCapture={() => onOpenChange(false)}>
          <AskRulesButton ruleId={rule.ruleId} variant="primary" />
        </span>
      }
    >
      <div className="flex flex-col gap-4 pb-2">
        <section className="flex flex-col gap-1 rounded-lg bg-neutral-bg3 p-4">
          <h3 className="text-subtitle text-neutral-fg1">
            {t("views.detail.fixHint")}
          </h3>
          <p className="text-body text-neutral-fg1">{pick(rule.fixHint)}</p>
        </section>

        <dl className="flex flex-col divide-y divide-neutral-stroke2">
          <Row label={t("views.detail.checkedBy")}>
            <span className="flex flex-wrap gap-x-3">
              <span>{t(`views.evaluator.${rule.evaluatorKind}`)}</span>
              <span>{t(`views.checkType.${rule.checkType}`)}</span>
            </span>
          </Row>
          <Row label={t("views.detail.pack")}>
            <span className="flex flex-wrap gap-x-2">
              <span className="font-mono">{rule.packId}</span>
              <span>
                {t("views.packVersion", { version: rule.packVersion })}
              </span>
            </span>
          </Row>
          {from ? (
            <Row label={t("views.detail.effectiveLabel")}>
              {to
                ? t("views.detail.effectiveUntil", { from, to })
                : t("views.detail.effective", { date: from })}
            </Row>
          ) : null}
          {typeof rule.lexiconTermCount === "number" &&
          rule.lexiconTermCount > 0 ? (
            <Row label={t("views.detail.lexiconLabel")}>
              {t("views.detail.lexiconTerms", { count: rule.lexiconTermCount })}
            </Row>
          ) : null}
        </dl>

        {rule.sources.length > 0 ? (
          <section className="flex flex-col gap-2">
            <h3 className="text-subtitle text-neutral-fg1">
              {t("views.detail.sources")}
            </h3>
            <ul className="flex flex-col gap-2">
              {rule.sources.map((source, index) => (
                <li
                  key={`${source.citation}-${index}`}
                  className="flex flex-col gap-0.5"
                >
                  {source.url ? (
                    <a
                      href={source.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="inline-flex items-start gap-1 rounded-md text-body text-brand-foreground underline-offset-2 focus-ring hover:underline"
                    >
                      {source.citation}
                      <ExternalLink
                        aria-hidden
                        strokeWidth={ICON_STROKE}
                        className="mt-1 size-3.5 shrink-0"
                      />
                    </a>
                  ) : (
                    <span className="text-body text-neutral-fg1">
                      {source.citation}
                    </span>
                  )}
                  <span className="text-caption text-neutral-fg3">
                    {t(`views.sourceStatus.${source.status}`)}
                  </span>
                </li>
              ))}
            </ul>
          </section>
        ) : null}

        <section className="flex flex-col gap-2">
          <h3 className="text-subtitle text-neutral-fg1">
            {t("views.detail.history")}
          </h3>
          {versions === undefined ? (
            <p className="text-caption text-neutral-fg3" role="status">
              {t("views.detail.loading")}
            </p>
          ) : versions === null ? (
            <p className="text-caption text-neutral-fg3">
              {t("views.detail.historyError")}
            </p>
          ) : versions.versions.length === 0 ? (
            <p className="text-caption text-neutral-fg3">
              {t("views.detail.historyEmpty")}
            </p>
          ) : (
            <ol className="flex flex-col gap-2">
              {versions.versions.map((v) => (
                <li
                  key={v.version}
                  className={cn(
                    "flex flex-col gap-1 rounded-md border px-3 py-2.5",
                    v.version === rule.packVersion
                      ? "border-primary bg-brand-subtle"
                      : "border-neutral-stroke2",
                  )}
                >
                  <p className="flex flex-wrap items-center gap-x-2 text-body text-neutral-fg1">
                    <span className="font-semibold">
                      {t("views.detail.version", { version: v.version })}
                    </span>
                    {v.version === rule.packVersion ? (
                      <span
                        className={badgeVariants({
                          appearance: "filled",
                          color: "brand",
                          size: "sm",
                        })}
                      >
                        {t("views.detail.current")}
                      </span>
                    ) : null}
                    {!v.verified ? <AdviceLabel /> : null}
                  </p>
                  {v.changeNote ? (
                    <p className="text-caption text-neutral-fg2">
                      {v.changeNote}
                    </p>
                  ) : null}
                  <p className="flex flex-wrap gap-x-3 text-caption text-neutral-fg3">
                    {date(v.publishedAt) ? (
                      <span>
                        {t("views.detail.published", {
                          date: date(v.publishedAt) ?? "",
                        })}
                      </span>
                    ) : null}
                    {date(v.effectiveFrom) ? (
                      <span>
                        {date(v.effectiveTo)
                          ? t("views.detail.effectiveUntil", {
                              from: date(v.effectiveFrom) ?? "",
                              to: date(v.effectiveTo) ?? "",
                            })
                          : t("views.detail.effective", {
                              date: date(v.effectiveFrom) ?? "",
                            })}
                      </span>
                    ) : null}
                    <span>
                      {t("views.detail.rules", { count: v.ruleCount })}
                    </span>
                  </p>
                </li>
              ))}
            </ol>
          )}
        </section>
      </div>
    </ResponsiveSheet>
  );
}
