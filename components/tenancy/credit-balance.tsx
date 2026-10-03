import { getLocale, getTranslations } from "next-intl/server";

import { Coins } from "lucide-react";

import { CountUpValue } from "@/components/home/count-up-value";
import type { ActionResult } from "@/lib/actions/action-result";
import type { CreditSummary } from "@/lib/actions/credits/credits.types";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/**
 * Credit count of the active tenant (credits, not Rupiah; FR-043) as compact
 * stats for the home header block: available (counts up on load), plus the
 * credits held by running work when there are any. White text, made for a
 * clay fill.
 */
export async function CreditBalance({
  result,
  className,
}: {
  result: ActionResult<CreditSummary>;
  className?: string;
}) {
  const t = await getTranslations("tenancy.credits");
  const th = await getTranslations("seller.home");
  const locale = await getLocale();
  const number = new Intl.NumberFormat(locale);

  if (!result.ok) {
    return (
      <p role="alert" className={cn("text-body font-semibold text-white", className)}>
        {t("loadError")}
      </p>
    );
  }

  return (
    <dl className={cn("flex flex-wrap gap-3", className)}>
      <div className="flex min-w-32 flex-col gap-0.5 rounded-lg bg-clay-700 px-4 py-2.5">
        <dt className="inline-flex items-center gap-1.5 text-caption font-semibold text-white">
          <Coins aria-hidden strokeWidth={ICON_STROKE} className="size-4" />
          {th("creditsLabel")}
        </dt>
        <dd className="font-display text-title1 font-extrabold text-white metric">
          <CountUpValue value={result.data.available} />
          <span className="sr-only"> {t("available")}</span>
        </dd>
      </div>
      {result.data.reserved > 0 ? (
        <div className="flex min-w-32 flex-col gap-0.5 rounded-lg bg-clay-700 px-4 py-2.5">
          <dt className="text-caption font-semibold text-white">{th("heldLabel")}</dt>
          <dd className="font-display text-title1 font-extrabold text-white metric">
            {number.format(result.data.reserved)}
            <span className="sr-only"> {t("reserved", { count: result.data.reserved })}</span>
          </dd>
        </div>
      ) : null}
    </dl>
  );
}
