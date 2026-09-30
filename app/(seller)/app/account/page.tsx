import { getTranslations } from "next-intl/server";
import Link from "next/link";

import { ChevronRight, LogOut } from "lucide-react";

import { LanguageToggle } from "@/components/layout/language-toggle";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { signOutAction } from "@/lib/actions/auth/auth.actions";
import { readSession } from "@/lib/actions/auth/auth.repository";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { hasPlatformOps } from "@/lib/auth/ops";
import { OPS_ACCOUNT_ICON, OPS_EVAL_HREF } from "@/lib/nav/ops-menu";
import { SETTINGS_MENU } from "@/lib/nav/seller-menu";
import { SETTINGS_MENU } from "@/lib/nav/settings-menu";

export async function generateMetadata() {
  const t = await getTranslations("seller.account");
  return { title: t("title") };
}

/** Profile, device preferences, settings link and sign-out (T069). */
export default async function AccountPage() {
  const t = await getTranslations("seller.account");
  const tc = await getTranslations("common");
  const tPlan = await getTranslations("tenancy.plan");
  const tEval = await getTranslations("eval.nav");
  const [ctx, session] = await Promise.all([getTenantContext(), readSession()]);
  if (!ctx.ok || !session) return null;

  const rows: Array<[string, string]> = [
    [t("name"), ctx.data.displayName],
    [t("email"), ctx.data.email ?? session.email],
    [t("signInMethod"), t(`provider.${session.provider}`)],
    [t("shop"), ctx.data.tenant.displayName],
    [t("plan"), tPlan(ctx.data.tenant.plan)],
  ];

  return (
    <PageContainer size="sm">
      <PageHeader title={t("title")} />
      <div className="flex flex-col gap-4">
        <Card className="p-4 sm:p-5">
          <h2 className="text-subtitle font-semibold text-neutral-fg1">
            {t("profile")}
          </h2>
          <dl className="mt-3 flex flex-col divide-y divide-neutral-stroke2">
            {rows.map(([label, value]) => (
              <div key={label} className="flex flex-wrap gap-x-4 py-2">
                <dt className="w-32 shrink-0 text-body text-neutral-fg3">
                  {label}
                </dt>
                <dd className="min-w-0 flex-1 break-words text-body text-neutral-fg1">
                  {value}
                </dd>
              </div>
            ))}
          </dl>
        </Card>

        <Card className="p-4 sm:p-5">
          <h2 className="text-subtitle font-semibold text-neutral-fg1">
            {t("preferences")}
          </h2>
          <div className="mt-3 flex min-h-11 items-center justify-between gap-3">
            <span className="text-body text-neutral-fg1">
              {tc("language.label")}
            </span>
            <LanguageToggle />
          </div>
          <div className="mt-2 flex min-h-11 items-center justify-between gap-3">
            <span className="text-body text-neutral-fg1">
              {tc("theme.label")}
            </span>
            <ThemeToggle appearance="subtle" />
          </div>
        </Card>

        {SETTINGS_MENU.map((item) => (
          <Card key={item.id} interactive className="p-0">
            <Link
              href={item.href}
              className="flex min-h-14 items-center gap-3 rounded-lg px-4 py-3 outline-hidden focus-ring"
            >
              <item.icon
                aria-hidden
                strokeWidth={1.5}
                className="size-5 shrink-0 text-brand-foreground"
              />
              <span className="min-w-0 flex-1">
                <span className="block text-body font-semibold text-neutral-fg1">
                  {t(item.labelKey)}
                </span>
                <span className="block text-caption text-neutral-fg3">
                  {t(item.hintKey)}
                </span>
              </span>
              <ChevronRight
                aria-hidden
                strokeWidth={1.5}
                className="size-4 shrink-0 text-neutral-fg3"
              />
            </Link>
          </Card>
        ))}

        {hasPlatformOps(session) ? (
          <Card interactive className="p-0">
            <Link
              href={OPS_EVAL_HREF}
              className="flex min-h-14 items-center gap-3 rounded-lg px-4 py-3 outline-hidden focus-ring"
            >
              <OPS_ACCOUNT_ICON
                aria-hidden
                strokeWidth={1.5}
                className="size-5 shrink-0 text-brand-foreground"
              />
              <span className="min-w-0 flex-1">
                <span className="block text-body font-semibold text-neutral-fg1">
                  {tEval("accountLink")}
                </span>
                <span className="block text-caption text-neutral-fg3">
                  {tEval("accountHint")}
                </span>
              </span>
              <ChevronRight
                aria-hidden
                strokeWidth={1.5}
                className="size-4 shrink-0 text-neutral-fg3"
              />
            </Link>
          </Card>
        ) : null}

        <form action={signOutAction}>
          <Button
            type="submit"
            variant="outline"
            size="lg"
            className="min-h-11 w-full"
          >
            <LogOut aria-hidden />
            {tc("signOut")}
          </Button>
        </form>
      </div>
    </PageContainer>
  );
}
