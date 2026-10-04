import { Suspense } from "react";

import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { Store } from "lucide-react";

import { CreditBalance } from "@/components/tenancy/credit-balance";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import type { ActionResult } from "@/lib/actions/action-result";
import type { CreditSummary } from "@/lib/actions/credits/credits.types";
import { cn } from "@/lib/utils";

import { BrandScoreChip, BrandScoreChipSkeleton } from "./brand-score-chip";

export type StripTile = { key: string; href: string; src: string; alt: string };

/**
 * Clay header block of the seller Home: shop name as the eyebrow, then the
 * greeting with the user's first name (shop first, person second), credits
 * that count up and the streamed brand score chip. From lg the right half
 * shows the last 3 promo images (or product photos while there are none).
 */
export async function HomeHeader({
  shopName,
  firstName,
  credits,
  strip,
  stripKind,
  className,
}: {
  shopName: string;
  firstName: string;
  credits: ActionResult<CreditSummary>;
  strip: StripTile[];
  stripKind: "promos" | "products" | "mixed";
  className?: string;
}) {
  const t = await getTranslations("seller.home");
  return (
    <section
      aria-labelledby="home-greeting"
      className={cn(
        "grid grid-cols-1 gap-5 rounded-lg bg-clay-500 p-5 text-white sm:p-6 lg:gap-6 lg:p-7",
        strip.length > 0 && "lg:grid-cols-2",
        className,
      )}
    >
      <div className="flex min-w-0 flex-col justify-between gap-5">
        <div className="flex min-w-0 flex-col gap-1">
          <p className="inline-flex min-w-0 items-center gap-1.5 text-subtitle font-semibold text-white/90">
            <Store aria-hidden strokeWidth={ICON_STROKE} className="size-4 shrink-0" />
            <span className="sr-only">{t("shopLabel")}: </span>
            <span className="truncate">{shopName}</span>
          </p>
          <h1 id="home-greeting" className="font-display text-title1 text-balance">
            {t("greeting", { name: firstName })}
          </h1>
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <CreditBalance result={credits} />
          <Suspense fallback={<BrandScoreChipSkeleton />}>
            <BrandScoreChip />
          </Suspense>
        </div>
      </div>

      {strip.length > 0 ? (
        <div className="hidden min-w-0 flex-col justify-between gap-2 lg:flex">
          <p className="text-right text-caption font-semibold text-white/90">{t(`strip.${stripKind}`)}</p>
          <ul className="flex justify-end gap-2 stagger-in">
            {strip.map((tile) => (
              <li key={tile.key} className="w-[calc((100%-1rem)/3)] min-w-0">
                <Link
                  href={tile.href}
                  className="block overflow-hidden rounded-lg bg-clay-700 outline-hidden focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white"
                >
                  {/* Read links are short-lived signed URLs; next/image would cache them. */}
                  <img
                    src={tile.src}
                    alt={tile.alt}
                    loading="lazy"
                    decoding="async"
                    referrerPolicy="no-referrer"
                    className="aspect-[4/5] w-full object-cover text-transparent transition-opacity duration-150 ease-jr hover:opacity-90 motion-reduce:transition-none"
                  />
                </Link>
              </li>
            ))}
          </ul>
        </div>
      ) : null}
    </section>
  );
}
