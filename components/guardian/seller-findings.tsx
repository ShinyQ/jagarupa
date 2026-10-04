"use client";

import { type ReactNode, useId } from "react";

import { useTranslations } from "next-intl";

import { ChevronDown } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { MessageBar } from "@/components/ui/message-bar";
import { localizeError } from "@/lib/i18n/error-message";

import { FindingNote } from "./finding-note";
import { type DisplayFinding, FIX_TIERS, type FixTier, fixHintOf, tierOf } from "./guardian-model";
import type { GuardianReportState } from "./use-guardian-report";

function Disclosure({
  summary,
  children,
}: {
  summary: string;
  children: ReactNode;
}) {
  return (
    <details className="group/d flex flex-col rounded-md border border-neutral-stroke2">
      <summary className="flex min-h-11 cursor-pointer list-none items-center gap-2 rounded-md px-3 text-body font-semibold text-neutral-fg1 outline-hidden focus-ring hover:bg-subtle-hover [&::-webkit-details-marker]:hidden">
        <span className="min-w-0 flex-1">{summary}</span>
        <ChevronDown
          aria-hidden
          strokeWidth={ICON_STROKE}
          className="size-4 shrink-0 text-neutral-fg2 transition-transform duration-150 ease-jr group-open/d:rotate-180 motion-reduce:transition-none"
        />
      </summary>
      <div className="flex flex-col gap-2 px-3 pt-1 pb-3">{children}</div>
    </details>
  );
}

/**
 * Seller findings on the result (017 B5, FR-053, FR-057): the open findings
 * grouped as "Must change", "Worth fixing" and "Minor", each with one plain
 * fix line; findings already handled (fixed in post or made again) sit in a
 * closed disclosure. BLOCKER findings are always listed, never dismissible.
 * Notes with a region highlight their mark on the image.
 */
export function SellerFindings({
  state,
  items,
  active,
  onSelect,
  onRetry,
  footer,
}: {
  state: GuardianReportState;
  items: DisplayFinding[];
  active: number | null;
  onSelect: (n: number) => void;
  onRetry: () => void;
  /** Extra tools under the findings ("Check product"). */
  footer?: ReactNode;
}) {
  const t = useTranslations();
  const te = useTranslations("errors");
  const uid = useId();
  const open = items.filter((item) => item.group === "check");
  const handled = items.filter((item) => item.group !== "check");
  const byTier = (tier: FixTier) => open.filter((item) => tierOf(item.finding.severity) === tier);
  const serious = open.some((item) => tierOf(item.finding.severity) !== "minor");
  const hint = (item: DisplayFinding) => t(`result.fixHint.${fixHintOf(item.finding)}`);

  const note = (item: DisplayFinding, withHint: boolean) => (
    <li key={item.n}>
      <FindingNote
        item={item}
        active={active === item.n}
        onSelect={onSelect}
        hint={withHint ? hint(item) : undefined}
      />
    </li>
  );

  return (
    <section
      aria-labelledby={`${uid}-title`}
      className="flex flex-col gap-4 rounded-lg border border-neutral-stroke2 bg-card p-4"
      data-testid="guardian-report"
    >
      <h2 id={`${uid}-title`} className="text-title3 text-neutral-fg1">
        {t("result.findings.title")}
      </h2>
      {state.status === "loading" ? (
        <div className="flex flex-col gap-2">
          <span className="sr-only" role="status">
            {t("guardian.report.loading")}
          </span>
          <div aria-hidden className="h-12 skeleton-shimmer rounded-md" />
          <div aria-hidden className="h-12 skeleton-shimmer rounded-md" />
        </div>
      ) : state.status === "unavailable" ? (
        <MessageBar intent="info">{t("guardian.report.unavailable")}</MessageBar>
      ) : state.status === "error" ? (
        <MessageBar intent="error">
          <span className="flex flex-wrap items-center gap-2">
            {`${t("guardian.report.error")} ${localizeError(te, state.error)}`}
            <Button type="button" variant="outline" className="min-h-11" onClick={onRetry}>
              {t("guardian.report.retry")}
            </Button>
          </span>
        </MessageBar>
      ) : (
        <>
          {open.length === 0 ? (
            <p className="text-body text-neutral-fg2">{t("result.findings.none")}</p>
          ) : (
            FIX_TIERS.map((tier) => {
              const list = byTier(tier);
              if (list.length === 0) return null;
              const label = t(`result.findings.tier.${tier}`, { count: list.length });
              if (tier === "minor" && serious) {
                return (
                  <Disclosure key={tier} summary={label}>
                    <ol className="flex flex-col gap-2">{list.map((item) => note(item, true))}</ol>
                  </Disclosure>
                );
              }
              const headingId = `${uid}-${tier}`;
              return (
                <section key={tier} aria-labelledby={headingId} className="flex flex-col gap-2">
                  <div className="flex flex-col gap-0.5">
                    <h3 id={headingId} className="text-body font-semibold text-neutral-fg1">
                      {label}
                    </h3>
                    <p className="text-caption text-neutral-fg3">{t(`result.findings.tierHint.${tier}`)}</p>
                  </div>
                  <ol className="flex flex-col gap-2">{list.map((item) => note(item, true))}</ol>
                </section>
              );
            })
          )}
          {handled.length > 0 ? (
            <Disclosure summary={t("result.findings.handled", { count: handled.length })}>
              <p className="text-caption text-neutral-fg3">{t("result.findings.handledHint")}</p>
              <ol className="flex flex-col gap-2">{handled.map((item) => note(item, false))}</ol>
            </Disclosure>
          ) : null}
          {footer}
        </>
      )}
    </section>
  );
}
