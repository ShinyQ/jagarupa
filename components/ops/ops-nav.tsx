"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { ArrowLeft, LogOut } from "lucide-react";
import { useTranslations } from "next-intl";

import { LanguageToggle } from "@/components/layout/language-toggle";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { signOutAction } from "@/lib/actions/auth/auth.actions";
import { isOpsNavActive, OPS_MENU } from "@/lib/nav/ops-menu";
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

type Tone = "rail" | "sheet";

const rowClass =
  "relative flex h-11 w-full items-center gap-3 rounded-md px-3 text-body outline-hidden focus-ring transition-colors duration-150 ease-jr motion-reduce:transition-none";

/**
 * Operator destinations (`OPS_MENU`) on the espresso rail (md and up) or in
 * the mobile menu sheet. Selected = filled row with a 3px clay bar.
 */
export function OpsNav({
  tone,
  onNavigate,
}: {
  tone: Tone;
  onNavigate?: () => void;
}) {
  const t = useTranslations("eval");
  const pathname = usePathname() ?? "";
  return (
    <nav aria-label={t("shell.navLabel")}>
      <ul className="flex flex-col gap-1">
        {OPS_MENU.map((item) => {
          const active = isOpsNavActive(pathname, item);
          const Icon = item.icon;
          return (
            <li key={item.id}>
              <Link
                href={item.href}
                aria-current={active ? "page" : undefined}
                onClick={onNavigate}
                className={cn(
                  rowClass,
                  tone === "rail"
                    ? active
                      ? "bg-nav-active-bg font-semibold text-nav-active-fg"
                      : "text-nav-fg hover:bg-nav-hover-bg hover:text-nav-active-fg active:bg-nav-pressed-bg"
                    : active
                      ? "bg-brand-subtle font-semibold text-brand-subtle-foreground"
                      : "text-neutral-fg1 hover:bg-subtle-hover active:bg-subtle-pressed",
                )}
              >
                {active ? (
                  <span
                    aria-hidden
                    className={cn(
                      "absolute inset-y-2 left-0 w-[3px] rounded-full",
                      tone === "rail" ? "bg-nav-active-bar" : "bg-primary",
                    )}
                  />
                ) : null}
                <Icon
                  aria-hidden
                  strokeWidth={ICON_STROKE}
                  className={cn(
                    "size-5 shrink-0",
                    tone === "rail" &&
                      (active ? "text-nav-active-fg" : "text-nav-icon"),
                  )}
                />
                <span className="min-w-0 flex-1 truncate">
                  {t(`nav.${item.labelKey}`)}
                </span>
              </Link>
            </li>
          );
        })}
      </ul>
    </nav>
  );
}

/** Back to the seller app (tenant members only), preferences and sign-out. */
export function OpsNavFooter({
  tone,
  hasTenant,
}: {
  tone: Tone;
  hasTenant: boolean;
}) {
  const t = useTranslations("eval.shell");
  const tc = useTranslations("common");
  const rail = tone === "rail";
  const linkClass = cn(
    rowClass,
    rail
      ? "text-nav-fg hover:bg-nav-hover-bg hover:text-nav-active-fg active:bg-nav-pressed-bg"
      : "text-neutral-fg1 hover:bg-subtle-hover active:bg-subtle-pressed",
  );
  const iconClass = cn("size-5 shrink-0", rail && "text-nav-icon");
  return (
    <div
      className={cn(
        "flex flex-col gap-1 border-t pt-3",
        rail ? "border-nav-border" : "border-neutral-stroke2",
      )}
    >
      {hasTenant ? (
        <Link href="/app" className={linkClass}>
          <ArrowLeft aria-hidden strokeWidth={ICON_STROKE} className={iconClass} />
          <span className="min-w-0 flex-1 truncate">{t("backToApp")}</span>
        </Link>
      ) : null}
      <form action={signOutAction}>
        <button type="submit" className={linkClass}>
          <LogOut aria-hidden strokeWidth={ICON_STROKE} className={iconClass} />
          <span className="min-w-0 flex-1 truncate text-left">
            {tc("signOut")}
          </span>
        </button>
      </form>
      <div className="flex items-center justify-between gap-2 px-1 pt-1">
        <LanguageToggle appearance={rail ? "rail" : "subtle"} />
        <ThemeToggle appearance={rail ? "rail" : "subtle"} />
      </div>
    </div>
  );
}
