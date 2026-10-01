"use client";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { isOpsNavActive, OPS_MENU } from "@/lib/nav/ops-menu";
import { cn } from "@/lib/utils";

/** Tab row of the operator eval area; selected tab = brand underline. */
export function OpsNav() {
  const t = useTranslations("eval");
  const pathname = usePathname() ?? "";
  return (
    <nav
      aria-label={t("shell.navLabel")}
      className="flex shrink-0 scrollbar-thin gap-1 overflow-x-auto border-b border-neutral-stroke2 bg-card px-2 sm:px-4"
    >
      {OPS_MENU.map((item) => {
        const active = isOpsNavActive(pathname, item);
        const Icon = item.icon;
        return (
          <Link
            key={item.id}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={cn(
              "flex min-h-11 shrink-0 items-center gap-1.5 border-b-2 px-3 text-body outline-hidden focus-ring transition-colors duration-100 ease-fluent motion-reduce:transition-none",
              active
                ? "border-brand-foreground font-semibold text-neutral-fg1"
                : "border-transparent text-neutral-fg2 hover:bg-subtle-hover hover:text-neutral-fg1",
            )}
          >
            <Icon aria-hidden className="size-4" strokeWidth={1.5} />
            {t(`nav.${item.labelKey}`)}
          </Link>
        );
      })}
    </nav>
  );
}
