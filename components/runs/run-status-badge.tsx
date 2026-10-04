"use client";

import { useTranslations } from "next-intl";

import { Badge, type BadgeColor } from "@/components/ui/badge";
import type { Run, RunState } from "@/lib/actions/runs/runs.types";

const COLOR: Record<RunState, BadgeColor> = {
  queued: "neutral",
  running: "brand",
  succeeded: "success",
  failed: "danger",
  blocked: "warning",
  cancelled: "neutral",
};

type Verdict = NonNullable<Run["verdictStatus"]>;

/** Passed and approved teal, review amber, blocked crimson. */
const VERDICT_COLOR: Record<Verdict, BadgeColor> = {
  passed: "success",
  review: "warning",
  blocked: "danger",
  approved: "success",
};

export function RunStatusBadge({ state }: { state: RunState }) {
  const t = useTranslations("runs.state");
  return (
    <Badge appearance="tint" color={COLOR[state] ?? "neutral"} dot>
      {t(state)}
    </Badge>
  );
}

/** A promo's check verdict once it has one; otherwise the plain run state. */
export function RunResultBadge({ run }: { run: Pick<Run, "state" | "verdictStatus"> }) {
  const t = useTranslations("runs.verdict");
  const verdict = run.verdictStatus;
  if (!verdict || !(verdict in VERDICT_COLOR)) return <RunStatusBadge state={run.state} />;
  return (
    <Badge appearance="tint" color={VERDICT_COLOR[verdict]} dot>
      {t(verdict)}
    </Badge>
  );
}
