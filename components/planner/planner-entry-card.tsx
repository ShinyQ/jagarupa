import { useTranslations } from "next-intl";
import Link from "next/link";

import { ArrowRight, CalendarRange } from "lucide-react";

import { PLANNER_HREF } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/**
 * Entry to "Rencana Promo" from the seller home (the bottom nav stays at 5):
 * a teal action block with one "Siapkan promo" button. Fixed teal fill and
 * white text in both themes (color blocks do not invert).
 */
export function PlannerEntryCard({ className }: { className?: string }) {
  const t = useTranslations("planner.entry");
  return (
    <section
      aria-labelledby="planner-entry-title"
      className={cn("flex flex-col gap-4 rounded-lg bg-teal-500 p-5 text-white sm:p-6", className)}
    >
      <div className="flex items-start gap-3">
        <span className="flex size-11 shrink-0 items-center justify-center rounded-md bg-white/15">
          <CalendarRange aria-hidden strokeWidth={ICON_STROKE} className="size-6" />
        </span>
        <div className="flex min-w-0 flex-col gap-1">
          <p className="text-caption font-semibold uppercase tracking-wide text-white/85">{t("eyebrow")}</p>
          <h2 id="planner-entry-title" className="text-title3">
            {t("title")}
          </h2>
          <p className="text-body text-white/90">{t("body")}</p>
        </div>
      </div>
      <Link
        href={PLANNER_HREF}
        className="inline-flex h-12 items-center justify-center gap-2 self-stretch rounded-md bg-white px-5 text-subtitle font-semibold text-teal-700 outline-hidden transition-colors duration-150 ease-jr hover:bg-white/90 active:bg-white/80 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-white motion-reduce:transition-none sm:self-start"
      >
        {t("cta")}
        <ArrowRight aria-hidden strokeWidth={ICON_STROKE} className="size-5" />
      </Link>
    </section>
  );
}
