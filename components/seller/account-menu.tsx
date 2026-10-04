"use client";

import { type ComponentType, forwardRef, useCallback, useState } from "react";

import { usePathname } from "next/navigation";

import { ChevronsUpDown } from "lucide-react";
import { useTranslations } from "next-intl";

import { isAccountActive } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";

import type { AccountMenuPanelProps } from "./account-menu-panel";
import { ShopAvatar } from "./shop-avatar";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

export type AccountMenuProps = {
  tenantName: string;
  demo: boolean;
  showOps: boolean;
  /** `avatar`: round header button. `rail`: full-width shop block on the rail. */
  variant: "avatar" | "rail";
};

type TriggerProps = React.ButtonHTMLAttributes<HTMLButtonElement> &
  Pick<AccountMenuProps, "tenantName" | "demo" | "variant">;

/** The avatar or shop block that opens the Akun menu (also the Radix trigger). */
export const AccountMenuTrigger = forwardRef<HTMLButtonElement, TriggerProps>(
  function AccountMenuTrigger(
    { tenantName, demo, variant, className, ...props },
    ref,
  ) {
    const t = useTranslations("common");
    const active = isAccountActive(usePathname() ?? "");
    if (variant === "avatar") {
      return (
        <button
          ref={ref}
          type="button"
          aria-label={t("nav.openAccount")}
          aria-haspopup="menu"
          className={cn(
            "inline-flex size-11 shrink-0 items-center justify-center rounded-full outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover motion-reduce:transition-none",
            active && "bg-subtle-hover",
            className,
          )}
          {...props}
        >
          <ShopAvatar name={tenantName} />
        </button>
      );
    }
    return (
      <button
        ref={ref}
        type="button"
        aria-haspopup="menu"
        className={cn(
          "flex min-h-14 w-full items-center gap-3 rounded-md px-2 text-left text-nav-fg outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-nav-hover-bg active:bg-nav-pressed-bg data-[state=open]:bg-nav-hover-bg motion-reduce:transition-none",
          active && "bg-nav-active-bg",
          className,
        )}
        {...props}
      >
        <ShopAvatar name={tenantName} />
        <span className="flex min-w-0 flex-1 flex-col">
          <span className="truncate text-body font-semibold text-nav-active-fg">
            {tenantName}
          </span>
          <span className="truncate text-caption text-nav-section-fg">
            {demo ? t("demoBadge") : t("nav.shop")}
          </span>
        </span>
        <span className="sr-only">{t("nav.openAccount")}</span>
        <ChevronsUpDown
          aria-hidden
          strokeWidth={ICON_STROKE}
          className="size-4 shrink-0 text-nav-icon"
        />
      </button>
    );
  },
);

type Panel = ComponentType<AccountMenuPanelProps>;

/**
 * Akun menu entry (spec 017 IA). The Radix menu loads on first hover or
 * press, keeping it out of the seller first-load JS (FR-032).
 */
export function AccountMenu(props: AccountMenuProps) {
  const [panel, setPanel] = useState<{ Component: Panel } | null>(null);
  const [openOnLoad, setOpenOnLoad] = useState(false);

  const load = useCallback(() => {
    void import("./account-menu-panel").then((mod) =>
      setPanel({ Component: mod.AccountMenuPanel }),
    );
  }, []);

  if (panel) {
    return <panel.Component {...props} defaultOpen={openOnLoad} />;
  }
  return (
    <AccountMenuTrigger
      tenantName={props.tenantName}
      demo={props.demo}
      variant={props.variant}
      aria-expanded={false}
      onPointerEnter={load}
      onClick={() => {
        setOpenOnLoad(true);
        load();
      }}
    />
  );
}
