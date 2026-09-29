import type { ReactNode } from "react";

import Link from "next/link";

import { ChevronRight, type LucideIcon } from "lucide-react";

import type { StatTone } from "@/components/ui/stat-card";
import { cn } from "@/lib/utils";

export type CardListTone = StatTone;

const toneClass: Record<CardListTone, string> = {
  brand: "bg-tone-brand-bg text-tone-brand-fg",
  green: "bg-tone-green-bg text-tone-green-fg",
  teal: "bg-tone-teal-bg text-tone-teal-fg",
  orange: "bg-tone-orange-bg text-tone-orange-fg",
  purple: "bg-tone-purple-bg text-tone-purple-fg",
  red: "bg-tone-red-bg text-tone-red-fg",
};

export type CardListItem = {
  id: string;
  href: string;
  title: ReactNode;
  description?: ReactNode;
  icon: LucideIcon;
  tone?: CardListTone;
  meta?: ReactNode;
};

/** Admin center style link list: icon square, title, description, chevron. */
export function CardList({
  items,
  className,
}: {
  items: CardListItem[];
  className?: string;
}) {
  return (
    <ul className={cn("divide-y divide-neutral-stroke2", className)}>
      {items.map((item) => (
        <li key={item.id}>
          <Link
            href={item.href}
            className="group/row flex min-h-11 items-center gap-3 px-5 py-2.5 focus-ring transition-colors duration-100 ease-fluent hover:bg-subtle-hover active:bg-subtle-pressed"
          >
            <span
              className={cn(
                "flex size-8 shrink-0 items-center justify-center rounded-md",
                toneClass[item.tone ?? "brand"],
              )}
            >
              <item.icon className="size-4" strokeWidth={1.75} aria-hidden />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block truncate text-body font-semibold text-neutral-fg1">
                {item.title}
              </span>
              {item.description ? (
                <span className="block truncate text-caption text-neutral-fg3">
                  {item.description}
                </span>
              ) : null}
            </span>
            {item.meta ? <span className="shrink-0">{item.meta}</span> : null}
            <ChevronRight
              className="h-4 w-4 shrink-0 text-neutral-fg3 group-hover/row:text-neutral-fg1"
              strokeWidth={1.5}
              aria-hidden
            />
          </Link>
        </li>
      ))}
    </ul>
  );
}

export function CardListSkeleton({ rows = 3 }: { rows?: number }) {
  return (
    <div className="divide-y divide-neutral-stroke2" aria-hidden>
      {Array.from({ length: rows }).map((_, i) => (
        <div key={i} className="flex items-center gap-3 px-5 py-2.5">
          <div className="size-8 skeleton-shimmer rounded-md" />
          <div className="flex-1 space-y-1.5">
            <div className="h-3.5 w-1/2 skeleton-shimmer rounded-sm" />
            <div className="h-3 w-3/4 skeleton-shimmer rounded-sm" />
          </div>
        </div>
      ))}
    </div>
  );
}
