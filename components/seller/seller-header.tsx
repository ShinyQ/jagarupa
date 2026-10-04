import Link from "next/link";

import { getTranslations } from "next-intl/server";

import { NotificationBell } from "@/components/layout/notification-bell";
import { HOME_HREF } from "@/lib/nav/seller-menu";
import { cn } from "@/lib/utils";

import { AccountMenu } from "./account-menu";
import { BrandMark } from "./brand-mark";

/**
 * Slim white seller header below md (spec 017): mark, active shop name, demo
 * marker, notifications and the avatar that opens the Akun menu. The rail
 * takes over from md up.
 */
export async function SellerHeader({
  tenantName,
  demo,
  showOps,
  className,
}: {
  tenantName: string;
  demo: boolean;
  showOps: boolean;
  className?: string;
}) {
  const t = await getTranslations("common");
  return (
    <header
      className={cn(
        "flex h-14 shrink-0 items-center gap-2 border-b border-neutral-stroke2 bg-card pr-2 pl-3 text-foreground dark:bg-canvas",
        className,
      )}
    >
      <Link
        href={HOME_HREF}
        aria-label={t("appName")}
        className="flex size-11 shrink-0 items-center justify-center rounded-md outline-hidden focus-ring"
      >
        <BrandMark />
      </Link>
      <p className="min-w-0 flex-1 truncate text-subtitle font-semibold">
        {tenantName}
      </p>
      {demo ? (
        <span className="shrink-0 rounded-full bg-brand-subtle px-2 py-0.5 text-caption font-semibold text-brand-subtle-foreground">
          {t("demoBadge")}
        </span>
      ) : null}
      <NotificationBell />
      <AccountMenu
        tenantName={tenantName}
        demo={demo}
        showOps={showOps}
        variant="avatar"
      />
    </header>
  );
}
