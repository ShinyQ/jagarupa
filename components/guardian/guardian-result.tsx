"use client";

import { useEffect, useMemo, useState } from "react";

import { useTranslations } from "next-intl";

import { CandidateImage } from "@/components/campaign/candidate-image";
import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { getGuardianReport } from "@/lib/actions/guardian/get-guardian-report";
import { localizeError } from "@/lib/i18n/error-message";
import type { GuardianReport } from "@/lib/types/guardian";

import { FidelitySlider } from "./fidelity-slider";
import { FindingDetail } from "./finding-detail";
import { FindingGroups } from "./finding-groups";
import { buildDisplayFindings, pickShownVerdict } from "./guardian-model";
import { RedPenOverlay } from "./red-pen-overlay";

type ReportState =
  | { key: string; status: "ready"; report: GuardianReport }
  | { key: string; status: "unavailable" }
  | { key: string; status: "error"; error: ActionErrorPayload };

/**
 * Guardian result (T059, US5): the final image with numbered red-pen marks,
 * the three seller finding groups, "Cek produk" and the "Detail" toggle.
 * Loading, no verdict yet (409 `GUARDIAN_REPORT_UNAVAILABLE`) and error
 * states keep the image visible. Marks can be hidden except BLOCKER ones
 * (FR-057).
 */
export function GuardianResult({
  runId,
  candidateId,
  imageAlt,
  refreshKey,
  onReport,
}: {
  runId: string;
  candidateId: string;
  imageAlt: string;
  /** Changes when the run reaches a new state, to fetch the report again. */
  refreshKey: string;
  /** Receives the loaded report, so the result verdict can count checks without another request. */
  onReport?: (report: GuardianReport | null) => void;
}) {
  const t = useTranslations("guardian.report");
  const te = useTranslations("errors");
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<ReportState | null>(null);
  const [active, setActive] = useState<number | null>(null);
  const [marksHidden, setMarksHidden] = useState(false);
  const key = `${runId}:${refreshKey}:${attempt}`;

  useEffect(() => {
    let cancelled = false;
    void getGuardianReport(runId).then((result) => {
      if (cancelled) return;
      if (result.ok) setState({ key, status: "ready", report: result.data });
      else if (result.error.code === "GUARDIAN_REPORT_UNAVAILABLE") setState({ key, status: "unavailable" });
      else setState({ key, status: "error", error: result.error });
    });
    return () => {
      cancelled = true;
    };
  }, [runId, key]);

  const current = state?.key === key ? state : null;
  // Keep the last report on screen while a refresh is in flight.
  const shownState = current ?? state;
  const report = shownState?.status === "ready" ? shownState.report : null;
  const shown = useMemo(() => (report ? pickShownVerdict(report, candidateId) : null), [report, candidateId]);
  const items = useMemo(() => (report ? buildDisplayFindings(report, shown) : []), [report, shown]);
  useEffect(() => {
    onReport?.(report);
  }, [report, onReport]);
  const withRegion = items.filter((item) => item.region !== null);
  const hasBlocker = items.some((item) => item.finding.severity === "BLOCKER" && item.group === "check");

  function select(n: number) {
    setActive((prev) => (prev === n ? null : n));
  }

  return (
    <div className="flex flex-col gap-4">
      <CandidateImage runId={runId} candidateId={candidateId} alt={imageAlt} layout="pane">
        {withRegion.length > 0 ? (
          <RedPenOverlay
            items={items}
            active={active}
            onSelect={select}
            hidden={marksHidden}
            label={t("marksLabel")}
          />
        ) : null}
      </CandidateImage>

      {withRegion.length > 0 ? (
        <div className="flex flex-col gap-1">
          <Button
            type="button"
            variant="outline"
            className="min-h-11 self-start"
            aria-pressed={marksHidden}
            onClick={() => setMarksHidden((v) => !v)}
          >
            {marksHidden ? t("showMarks") : t("hideMarks")}
          </Button>
          {hasBlocker ? <p className="text-caption text-neutral-fg3">{t("blockerNote")}</p> : null}
        </div>
      ) : null}

      <section aria-label={t("title")} className="flex flex-col gap-3" data-testid="guardian-report">
        <h3 className="text-title3 text-neutral-fg1">{t("title")}</h3>
        {shownState === null ? (
          <div className="flex flex-col gap-2">
            <span className="sr-only" role="status">
              {t("loading")}
            </span>
            <div aria-hidden className="h-12 skeleton-shimmer rounded-md" />
            <div aria-hidden className="h-12 skeleton-shimmer rounded-md" />
          </div>
        ) : shownState.status === "unavailable" ? (
          <MessageBar intent="info">{t("unavailable")}</MessageBar>
        ) : shownState.status === "error" ? (
          <MessageBar intent="error">
            <span className="flex flex-wrap items-center gap-2">
              {`${t("error")} ${localizeError(te, shownState.error)}`}
              <Button type="button" variant="outline" className="min-h-11" onClick={() => setAttempt((n) => n + 1)}>
                {t("retry")}
              </Button>
            </span>
          </MessageBar>
        ) : report ? (
          <>
            {hasBlocker && withRegion.length === 0 ? (
              <p className="text-caption text-neutral-fg3">{t("blockerNote")}</p>
            ) : null}
            <FindingGroups items={items} active={active} onSelect={select} />
            <FidelitySlider runId={runId} entries={report.fidelity} />
            <FindingDetail report={report} shown={shown} items={items} />
          </>
        ) : null}
      </section>
    </div>
  );
}
