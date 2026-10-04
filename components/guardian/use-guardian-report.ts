"use client";

import { useEffect, useMemo, useState } from "react";

import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { getGuardianReport } from "@/lib/actions/guardian/get-guardian-report";
import type { GuardianReport, GuardianReportVerdict } from "@/lib/types/guardian";

import { buildDisplayFindings, type DisplayFinding, pickShownVerdict } from "./guardian-model";

export type GuardianReportState =
  | { status: "loading" }
  | { status: "ready"; report: GuardianReport }
  | { status: "unavailable" }
  | { status: "error"; error: ActionErrorPayload };

type Keyed =
  | { key: string; status: "ready"; report: GuardianReport }
  | { key: string; status: "unavailable" }
  | { key: string; status: "error"; error: ActionErrorPayload };

/**
 * Guardian report of a run for the result screen (T059, 017): loads once per
 * run state, keeps the last report on screen while a refresh is in flight,
 * and derives the shown verdict and the numbered seller findings for the
 * final candidate. `retry` fetches again after an error.
 */
export function useGuardianReport(runId: string, candidateId: string | null, refreshKey: string) {
  const [attempt, setAttempt] = useState(0);
  const [state, setState] = useState<Keyed | null>(null);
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

  const report = state?.status === "ready" ? state.report : null;
  const shown: GuardianReportVerdict | null = useMemo(
    () => (report ? pickShownVerdict(report, candidateId) : null),
    [report, candidateId],
  );
  const items: DisplayFinding[] = useMemo(
    () => (report ? buildDisplayFindings(report, shown) : []),
    [report, shown],
  );
  const checks = useMemo(() => {
    const gates = shown?.hardGates ?? [];
    const evaluated = gates.filter((g) => g.result === "pass" || g.result === "fail");
    if (evaluated.length === 0) return null;
    return { passed: evaluated.filter((g) => g.result === "pass").length, total: evaluated.length };
  }, [shown]);

  const view: GuardianReportState =
    state === null
      ? { status: "loading" }
      : state.status === "ready"
        ? { status: "ready", report: state.report }
        : state.status === "unavailable"
          ? { status: "unavailable" }
          : { status: "error", error: state.error };

  return { state: view, report, shown, items, checks, retry: () => setAttempt((n) => n + 1) };
}
