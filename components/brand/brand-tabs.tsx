"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { Activity, Palette } from "lucide-react";

import { HEALTH_HREF } from "@/lib/nav/health-menu";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

const BRAND_HREF = "/app/brand";

const TABS = [
  { id: "kit", href: BRAND_HREF, icon: Palette },
  { id: "health", href: HEALTH_HREF, icon: Activity },
] as const;

function isActive(pathname: string, href: string): boolean {
  return pathname === href || pathname.startsWith(`${href}/`);
}

/**
 * Merek tabs (spec 017 IA 3.1): Kit (`/app/brand`) and Kesehatan
 * (`/app/health`, active on its subpages too). Segmented pill look of
 * `components/ui/tabs`, but as links with `aria-current` and 44px targets.
 */
export function BrandTabs({ className }: { className?: string }) {
  const t = useTranslations("brand.tabs");
  const pathname = usePathname() ?? "";

  return (
    <nav aria-label={t("label")} className={className}>
      <ul className="grid w-full grid-cols-2 gap-1 rounded-md bg-neutral-bg3 p-1 sm:inline-grid sm:w-auto">
        {TABS.map((tab) => {
          const active = isActive(pathname, tab.href);
          const Icon = tab.icon;
          return (
            <li key={tab.id} className="flex">
              <Link
                href={tab.href}
                aria-current={active ? "page" : undefined}
                className={cn(
                  "inline-flex min-h-11 w-full items-center justify-center gap-2 rounded-[10px] px-5 text-body whitespace-nowrap outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none",
                  active
                    ? "bg-card font-semibold text-neutral-fg1"
                    : "text-neutral-fg2 hover:bg-neutral-bg4 hover:text-neutral-fg1 active:bg-neutral-bg5",
                )}
              >
                <Icon
                  aria-hidden
                  strokeWidth={ICON_STROKE}
                  className={cn("size-[18px] shrink-0", active && "text-brand-foreground")}
                />
                {t(tab.id)}
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}
