import { getTranslations } from "next-intl/server";

import { Coins } from "lucide-react";

import { Card } from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionResult } from "@/lib/actions/action-result";
import type { CreditSummary } from "@/lib/actions/credits/credits.types";

/** Credit count of the active tenant (credits, not Rupiah; FR-043). */
export async function CreditBalance({
  result,
}: {
  result: ActionResult<CreditSummary>;
}) {
  const t = await getTranslations("tenancy.credits");
  const tc = await getTranslations("common");

  return (
    <Card className="p-4 sm:p-5">
      <div className="flex items-center gap-2">
        <Coins
          aria-hidden
          strokeWidth={1.5}
          className="size-5 text-brand-foreground"
        />
        <h2 className="text-body font-semibold text-neutral-fg1">
          {t("title")}
        </h2>
      </div>
      {result.ok ? (
        <>
          <p className="mt-2 text-caption text-neutral-fg3">{t("available")}</p>
          <p className="metric text-title1 font-semibold text-neutral-fg1 tabular-nums">
            {tc("credits", { count: result.data.available })}
          </p>
          {result.data.reserved > 0 ? (
            <p className="mt-1 text-caption text-neutral-fg2">
              {t("reserved", { count: result.data.reserved })}
            </p>
          ) : null}
        </>
      ) : (
        <MessageBar className="mt-3" intent="error">
          {t("loadError")}
        </MessageBar>
      )}
    </Card>
  );
}
