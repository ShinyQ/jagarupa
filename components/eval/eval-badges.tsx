"use client";

import { useTranslations } from "next-intl";

import { Badge, type BadgeColor } from "@/components/ui/badge";
import type { EvalGateResult } from "@/lib/types/eval";

const STATE_COLOR: Record<string, BadgeColor> = {
  queued: "neutral",
  running: "informative",
  summarizing: "informative",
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

/** `onFill` renders the "no gate" pill as a solid tint for use on a color block. */
export function EvalGateBadge({
  gate,
  onFill = false,
}: {
  gate: EvalGateResult | null;
  onFill?: boolean;
}) {
  const t = useTranslations("eval.common.gate");
  if (!gate) {
    return (
      <Badge appearance={onFill ? "tint" : "outline"} color="neutral">
        {t("none")}
      </Badge>
    );
  }
  return (
    <Badge
      appearance="tint"
      color={gate === "passed" ? "success" : "danger"}
      dot
    >
      {t(gate)}
    </Badge>
  );
}
