"use client";

import { CheckCircle2, Wallet } from "lucide-react";

import { MessageBar } from "@/components/ui/message-bar";
import type { PlanEstimate } from "@/lib/types/planner";

import { usePlannerText } from "./use-planner-text";

/** "Kredit cukup untuk X dari Y item" (FR-018): short items wait for credits, nothing fails. */
export function CoverageNote({ estimate }: { estimate: PlanEstimate }) {
  const { t, root } = usePlannerText();
  const all = estimate.coveredCount >= estimate.itemCount;
  return (
    <MessageBar
      intent={all ? "success" : "warning"}
      icon={all ? <CheckCircle2 /> : <Wallet />}
      title={
        all
          ? t("estimate.coverageAll")
          : t("estimate.coverage", { covered: estimate.coveredCount, total: estimate.itemCount })
      }
      layout="multiline"
    >
      {all
        ? t("estimate.coverageAllHint")
        : t("estimate.coverageShort", {
            credits: root("common.credits", { count: estimate.firstItemCredits }),
          })}
    </MessageBar>
  );
}
