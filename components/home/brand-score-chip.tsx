import { useTranslations } from "next-intl";
import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ShieldCheck } from "lucide-react";

import { HEALTH_HREF } from "@/lib/nav/health-menu";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

import { CountUpValue } from "./count-up-value";
import { brandScoreOf, loadHomeHealthCard } from "./home-data";

const CHIP =
  "inline-flex min-h-11 items-center gap-2 rounded-full bg-clay-700 px-4 text-body font-semibold text-white";

/**
 * Brand score chip on the clay block, streamed from the health card data in
 * its own Suspense so the greeting never waits. Hidden when the card fails.
 */
export async function BrandScoreChip() {
  const t = await getTranslations("seller.home.score");
  const card = await loadHomeHealthCard();
  if (!card.ok) return null;
  const score = brandScoreOf(card.data);
  return (
    <Link
      href={HEALTH_HREF}
      className={`${CHIP} outline-hidden transition-colors duration-150 ease-jr hover:bg-clay-800 active:bg-clay-900 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white motion-reduce:transition-none`}
    >
      <ShieldCheck aria-hidden strokeWidth={ICON_STROKE} className="size-4 shrink-0" />
      <span className="text-white/90">{t("label")}</span>
      {score === null ? (
        <span>{t("none")}</span>
      ) : (
        <span className="font-display text-subtitle font-extrabold metric">
          <CountUpValue value={score} />
          <span className="sr-only"> {t("outOf")}</span>
        </span>
      )}
    </Link>
  );
}

export function BrandScoreChipSkeleton() {
  const t = useTranslations("seller.home.score");
  return (
    <span role="status" aria-busy className={CHIP}>
      <ShieldCheck aria-hidden strokeWidth={ICON_STROKE} className="size-4 shrink-0" />
      <span className="text-white/90">{t("label")}</span>
      <span aria-hidden className="h-4 w-8 shimmer rounded-sm bg-white/25" />
      <span className="sr-only">{t("loading")}</span>
    </span>
  );
}
