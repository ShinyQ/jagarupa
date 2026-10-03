import { Languages, LogOut, Moon } from "lucide-react";
import { getTranslations } from "next-intl/server";

import { LanguageToggle } from "@/components/layout/language-toggle";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { ShopAvatar } from "@/components/seller/shop-avatar";
import { Card } from "@/components/ui/card";
import { signOutAction } from "@/lib/actions/auth/auth.actions";
import { readSession } from "@/lib/actions/auth/auth.repository";
import { getTenantContext } from "@/lib/actions/tenancy/tenancy.actions";
import { hasPlatformOps } from "@/lib/auth/ops";
import { OPS_ACCOUNT_ICON, OPS_EVAL_HREF } from "@/lib/nav/ops-menu";
import { SETTINGS_MENU } from "@/lib/nav/settings-menu";

import {
  ControlRow,
  LinkRow,
  RowIcon,
  SettingsGroup,
  settingsRowClass,
} from "./settings-group";

export async function generateMetadata() {
  const t = await getTranslations("seller.account");
  return { title: t("title") };
}

const TRUST_ITEMS = new Set(["rules", "audit"]);

/** Profile, settings groups, device preferences and sign-out (T069, spec 017). */
export default async function AccountPage() {
  const t = await getTranslations("seller.account");
  const tc = await getTranslations("common");
  const tPlan = await getTranslations("tenancy.plan");
  const tEval = await getTranslations("eval.nav");
  const [ctx, session] = await Promise.all([getTenantContext(), readSession()]);
  if (!ctx.ok || !session) return null;

  const name = ctx.data.displayName;
  const email = ctx.data.email ?? session.email;
  const role = ctx.data.roles[0];
  const facts: Array<[string, string]> = [
    [t("shop"), ctx.data.tenant.displayName],
    ...(role ? [[t("role"), t(`roles.${role}`)] as [string, string]] : []),
    [t("plan"), tPlan(ctx.data.tenant.plan)],
    [t("signInMethod"), t(`provider.${session.provider}`)],
  ];
  const shopItems = SETTINGS_MENU.filter((item) => !TRUST_ITEMS.has(item.id));
  const trustItems = SETTINGS_MENU.filter((item) => TRUST_ITEMS.has(item.id));

  return (
    <PageContainer size="sm" className="pb-24 md:pb-6">
      <PageHeader title={t("title")} divider={false} />
      <div className="flex flex-col gap-6">
        <Card className="p-4 md:p-5">
          <h2 className="sr-only">{t("profile")}</h2>
          <div className="flex items-center gap-4">
            <ShopAvatar
              name={name}
              className="size-16 font-display text-title3"
            />
            <div className="min-w-0 flex-1">
              <p className="text-title3 break-words text-neutral-fg1">
                <span className="sr-only">{t("name")}: </span>
                {name}
              </p>
              <p className="truncate text-body text-neutral-fg3">
                <span className="sr-only">{t("email")}: </span>
                {email}
              </p>
            </div>
          </div>
          <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3 border-t border-neutral-stroke2 pt-4">
            {facts.map(([label, value]) => (
              <div key={label} className="min-w-0">
                <dt className="text-caption text-neutral-fg3">{label}</dt>
                <dd className="text-body font-semibold break-words text-neutral-fg1">
                  {value}
                </dd>
              </div>
            ))}
          </dl>
        </Card>

        {shopItems.length > 0 ? (
          <SettingsGroup id="account-shop" title={t("groups.shop")}>
            {shopItems.map((item) => (
              <LinkRow
                key={item.id}
                href={item.href}
                icon={item.icon}
                label={t(item.labelKey)}
                hint={t(item.hintKey)}
              />
            ))}
          </SettingsGroup>
        ) : null}

        {trustItems.length > 0 ? (
          <SettingsGroup id="account-trust" title={t("groups.trust")}>
            {trustItems.map((item) => (
              <LinkRow
                key={item.id}
                href={item.href}
                icon={item.icon}
                label={t(item.labelKey)}
                hint={t(item.hintKey)}
              />
            ))}
          </SettingsGroup>
        ) : null}

        <SettingsGroup id="account-preferences" title={t("preferences")}>
          <ControlRow
            icon={Languages}
            label={tc("language.label")}
            control={<LanguageToggle />}
          />
          <ControlRow
            icon={Moon}
            label={tc("theme.label")}
            control={<ThemeToggle appearance="subtle" />}
          />
        </SettingsGroup>

        {hasPlatformOps(session) ? (
          <SettingsGroup id="account-ops" title={t("groups.ops")}>
            <LinkRow
              href={OPS_EVAL_HREF}
              icon={OPS_ACCOUNT_ICON}
              label={tEval("accountLink")}
              hint={tEval("accountHint")}
            />
          </SettingsGroup>
        ) : null}

        <SettingsGroup id="account-session">
          <li>
            <form action={signOutAction}>
              <button type="submit" className={settingsRowClass}>
                <RowIcon icon={LogOut} tone="danger" />
                <span className="min-w-0 flex-1 text-body font-semibold text-status-danger-fg">
                  {tc("signOut")}
                </span>
              </button>
            </form>
          </li>
        </SettingsGroup>
      </div>
    </PageContainer>
  );
}
