import { useTranslations } from "next-intl";
import Link from "next/link";

import { CalendarRange, ChevronRight } from "lucide-react";

import { PLANNER_HREF } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";

/** Entry to "Rencana Promo" from Studio and the seller home (the bottom nav stays at 5). */
export function PlannerEntryCard({ className }: { className?: string }) {
  const t = useTranslations("planner.entry");
  return (
    <Link
      href={PLANNER_HREF}
      className={cn(
        "flex min-h-16 items-center gap-3 rounded-lg border border-neutral-stroke2 bg-card px-4 py-3 outline-hidden focus-ring hover:border-border-strong hover:bg-subtle-hover active:bg-subtle-pressed",
        className,
      )}
    >
      <span className="flex size-10 shrink-0 items-center justify-center rounded-md bg-tone-brand-bg text-tone-brand-fg">
        <CalendarRange aria-hidden strokeWidth={1.5} className="size-5" />
      </span>
      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
        <span className="text-body font-semibold text-neutral-fg1">{t("title")}</span>
        <span className="text-caption text-neutral-fg3">{t("body")}</span>
      </span>
      <ChevronRight aria-hidden strokeWidth={1.5} className="size-4 shrink-0 text-neutral-fg3" />
    </Link>
  );
}
