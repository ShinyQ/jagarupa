"use client";

import { useTranslations } from "next-intl";

import { Badge, type BadgeColor } from "@/components/ui/badge";
import type { EvalGateResult } from "@/lib/types/eval";

const STATE_COLOR: Record<string, BadgeColor> = {
  queued: "neutral",
  running: "brand",
  summarizing: "brand",
  cancelling: "warning",
  complete: "success",
  partial: "warning",
  failed: "danger",
};

const KNOWN_STATES = Object.keys(STATE_COLOR);

export function EvalStateBadge({ state }: { state: string }) {
  const t = useTranslations("eval.common.state");
  const known = KNOWN_STATES.includes(state);
  return (
    <Badge appearance="tint" color={STATE_COLOR[state] ?? "neutral"} dot>
      {known ? t(state) : t("unknown")}
    </Badge>
  );
}

export function EvalGateBadge({ gate }: { gate: EvalGateResult | null }) {
  const t = useTranslations("eval.common.gate");
  if (!gate) {
    return (
      <Badge appearance="outline" color="neutral">
        {t("none")}
      </Badge>
    );
  }
  return (
    <Badge appearance="tint" color={gate === "passed" ? "success" : "danger"}>
      {t(gate)}
    </Badge>
  );
}
