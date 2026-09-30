"use client";

import { useTranslations } from "next-intl";

import { Badge, type BadgeColor } from "@/components/ui/badge";
import type { RunState } from "@/lib/actions/runs/runs.types";

const COLOR: Record<RunState, BadgeColor> = {
  queued: "neutral",
  running: "brand",
  succeeded: "success",
  failed: "danger",
  blocked: "warning",
  cancelled: "neutral",
};

export function RunStatusBadge({ state }: { state: RunState }) {
  const t = useTranslations("runs.state");
  return (
    <Badge appearance="tint" color={COLOR[state] ?? "neutral"} dot>
      {t(state)}
    </Badge>
  );
}
