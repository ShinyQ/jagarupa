"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { OPS_MENU } from "@/lib/nav/ops-menu";
import { cn } from "@/lib/utils";

/** Operator area sections (013 health, 010 T085 audit) in the app bar. */
export function OpsNav() {
  const t = useTranslations("ops.audit");
  const pathname = usePathname();
  return (
    <nav aria-label={t("navLabel")} className="flex items-center gap-1">
      {OPS_MENU.map((item) => {
        const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "inline-flex min-h-11 items-center rounded-md border px-3 text-body outline-hidden focus-ring-appbar",
              active ? "border-appbar-fg/60 font-semibold" : "border-transparent hover:border-appbar-fg/40",
            )}
          >
            {t(item.labelKey)}
          </Link>
        );
      })}
    </nav>
  );
}
