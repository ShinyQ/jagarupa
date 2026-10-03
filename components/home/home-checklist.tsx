import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ChevronRight, ImagePlus, Megaphone, Palette } from "lucide-react";

import { ICON_STROKE, ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";
import { BRAND_HREF, LIBRARY_HREF, STUDIO_HREF } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";

const STEPS = [
  { key: "photos", href: `${LIBRARY_HREF}/upload`, Icon: ImagePlus },
  { key: "brand", href: `${BRAND_HREF}/setup`, Icon: Palette },
  { key: "promo", href: STUDIO_HREF, Icon: Megaphone },
] as const;

export type ChecklistDone = Record<(typeof STEPS)[number]["key"], boolean>;

/**
 * New-seller checklist on the Home with real done marks (photos in the
 * library, an active brand kit, a first promo). The page shows it only while
 * a step is still open; the first open step is the highlighted one.
 */
export async function HomeChecklist({ done }: { done: ChecklistDone }) {
  const t = await getTranslations("seller.home");
  const doneCount = STEPS.filter((step) => done[step.key]).length;
  const nextKey = STEPS.find((step) => !done[step.key])?.key;

  return (
    <section aria-labelledby="home-checklist" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-1">
        <h2 id="home-checklist" className="text-title3 text-neutral-fg1">
          {t("checklistTitle")}
        </h2>
        <p className="text-body text-neutral-fg2 metric">
          {t("checklistProgress", { done: doneCount, total: STEPS.length })}
        </p>
      </div>
      <ol className="grid grid-cols-1 gap-3 stagger-in md:grid-cols-3">
        {STEPS.map(({ key, href, Icon }, index) => {
          const isDone = done[key];
          const isNext = key === nextKey;
          return (
            <li key={key} className="min-w-0">
              <Link
                href={href}
                aria-label={`${t(`checklist.${key}.title`)}${isDone ? `, ${t("checklistDone")}` : ""}`}
                className={cn(
                  "group flex h-full items-center gap-3 rounded-lg border bg-card p-4 outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed motion-reduce:transition-none md:flex-col md:items-start",
                  isNext ? "border-clay-500 border-2 p-[15px]" : "border-neutral-stroke2",
                )}
              >
                <span
                  className={cn(
                    "flex size-12 shrink-0 items-center justify-center rounded-lg",
                    isDone ? "bg-teal-500 text-white" : isNext ? "bg-tone-brand-bg text-tone-brand-fg" : "bg-neutral-bg3 text-neutral-fg1",
                  )}
                >
                  {isDone ? (
                    <svg
                      aria-hidden
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth={ICON_STROKE_BOLD}
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      className="size-6 animate-check-draw"
                    >
                      <path className="check-path" pathLength={1} d="M5 12.5l4.5 4.5L19 7.5" />
                    </svg>
                  ) : (
                    <Icon aria-hidden strokeWidth={ICON_STROKE} className="size-6" />
                  )}
                </span>
                <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                  <span className="text-caption font-semibold text-neutral-fg3 metric">
                    {isDone ? t("checklistDone") : t("checklistStep", { n: index + 1, total: STEPS.length })}
                  </span>
                  <span
                    className={cn(
                      "text-subtitle font-semibold",
                      isDone ? "text-neutral-fg2" : "text-neutral-fg1",
                    )}
                  >
                    {t(`checklist.${key}.title`)}
                  </span>
                  <span className="text-caption text-neutral-fg2">{t(`checklist.${key}.body`)}</span>
                </span>
                <ChevronRight aria-hidden strokeWidth={ICON_STROKE} className="size-5 shrink-0 text-neutral-fg3 md:hidden" />
              </Link>
            </li>
          );
        })}
      </ol>
    </section>
  );
}
