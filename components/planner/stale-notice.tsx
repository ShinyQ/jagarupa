"use client";

import { RefreshCw } from "lucide-react";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";

import { usePlannerText } from "./use-planner-text";

/** "Rencana sudah berubah, muat ulang" after a 412 PLAN_STALE (FR-046). */
export function StaleNotice({ onReload, pending }: { onReload: () => void; pending?: boolean }) {
  const { t } = usePlannerText();
  return (
    <MessageBar
      intent="warning"
      actions={
        <Button type="button" variant="outline" className="min-h-11" onClick={onReload} disabled={pending}>
          <RefreshCw aria-hidden />
          {t("common.reload")}
        </Button>
      }
    >
      {t("common.stale")}
    </MessageBar>
  );
}
