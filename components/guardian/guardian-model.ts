import type {
  FindingGroup,
  GuardianFinding,
  GuardianRegion,
  GuardianReport,
  GuardianReportVerdict,
  GuardianSeverity,
} from "@/lib/types/guardian";

/** A finding as shown to the seller: numbered, grouped, drawn when it has a region on the shown image. */
export type DisplayFinding = {
  n: number;
  group: FindingGroup;
  finding: GuardianFinding;
  verdictId: string;
  /** Normalized region on the shown image, when the finding belongs to that candidate. */
  region: GuardianRegion | null;
};

const SEVERITY_RANK: Record<GuardianSeverity, number> = {
  BLOCKER: 0,
  MAJOR: 1,
  MINOR: 2,
  INFO: 3,
};
const GROUP_ORDER: FindingGroup[] = ["check", "fixed", "remade"];

/** Server group, or derived from the status (FR-053): post applied, resolved later, else to check. */
export function groupOf(finding: GuardianFinding): FindingGroup {
  if (finding.group) return finding.group;
  if (finding.status === "fixed_in_post") return "fixed";
  if (finding.status === "resolved") return "remade";
  return "check";
}

function order(v: GuardianReportVerdict): number {
  return (v.stage === "final" ? 1000 : 0) + v.loop * 10 + v.attempt;
}

/** Latest verdict of the shown candidate (final gate first), else the latest verdict of the run. */
export function pickShownVerdict(
  report: GuardianReport,
  candidateId: string | null,
): GuardianReportVerdict | null {
  const sorted = [...report.verdicts].sort((a, b) => order(a) - order(b));
  const own = candidateId ? sorted.filter((v) => v.candidateId === candidateId) : [];
  return own.at(-1) ?? sorted.at(-1) ?? null;
}

function usableRegion(region: GuardianRegion | undefined): GuardianRegion | null {
  if (!Array.isArray(region) || region.length !== 4) return null;
  if (!region.every((v) => typeof v === "number" && Number.isFinite(v))) return null;
  return region[2] > 0 && region[3] > 0 ? region : null;
}

/**
 * Seller findings: "to check" from the shown verdict, "fixed" and "made again"
 * from every verdict of the run (deduplicated per rule), numbered in display
 * order so the notes and the red-pen marks share numbers.
 */
export function buildDisplayFindings(
  report: GuardianReport,
  shown: GuardianReportVerdict | null,
): DisplayFinding[] {
  const sorted = [...report.verdicts].sort((a, b) => order(a) - order(b));
  // "To check" comes from the shown verdict; at the final stage from every channel asset of the
  // latest attempt, so a BLOCKER on another channel is never hidden.
  const checkIds = new Set(
    shown === null
      ? []
      : shown.stage === "final"
        ? sorted
            .filter((v) => v.stage === "final" && v.attempt === shown.attempt)
            .map((v) => v.verdictId)
        : [shown.verdictId],
  );
  const byKey = new Map<string, Omit<DisplayFinding, "n">>();
  for (const verdict of sorted) {
    // Regions are normalized to the evaluated image: only in-loop verdicts of the shown
    // candidate are drawn on the candidate image (composed assets have their own layout).
    const onImage =
      shown !== null &&
      verdict.stage === "in_loop" &&
      !!shown.candidateId &&
      verdict.candidateId === shown.candidateId;
    for (const finding of verdict.findings) {
      const group = groupOf(finding);
      if (group === "check" && !checkIds.has(verdict.verdictId)) continue;
      const key = `${group}:${finding.ruleId}:${finding.checkId ?? ""}:${
        group === "check" ? `${verdict.channelId ?? ""}:${(finding.region ?? []).join(",")}` : ""
      }`;
      byKey.set(key, {
        group,
        finding,
        verdictId: verdict.verdictId,
        region: onImage ? usableRegion(finding.region) : null,
      });
    }
  }
  const items = [...byKey.values()].sort(
    (a, b) =>
      GROUP_ORDER.indexOf(a.group) - GROUP_ORDER.indexOf(b.group) ||
      SEVERITY_RANK[a.finding.severity] - SEVERITY_RANK[b.finding.severity],
  );
  return items.map((item, index) => ({ ...item, n: index + 1 }));
}
