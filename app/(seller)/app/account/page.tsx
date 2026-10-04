import { Coins, Languages, LogOut, Moon } from "lucide-react";
import { getLocale, getTranslations } from "next-intl/server";

import { LanguageToggle } from "@/components/layout/language-toggle";
import { PageContainer } from "@/components/layout/page-container";
import { PageHeader } from "@/components/layout/page-header";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { ShopAvatar } from "@/components/seller/shop-avatar";
import { SettingsForm } from "@/components/tenancy/settings-form";
import { badgeVariants } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { signOutAction } from "@/lib/actions/auth/auth.actions";
import { readSession } from "@/lib/actions/auth/auth.repository";
import { getCredits } from "@/lib/actions/credits/credits.actions";
import { getSettingsData } from "@/lib/actions/tenancy/settings.actions";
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

/*
  Account (T069, spec 017 polish B10). From lg a 5/7 split: who you are on the
  left (profile, plan and credits, device preferences, sign out) and the shop
  settings on the right (shop language inline, image engines, rules, audit).
  Phones stack profile, plan, settings, then preferences and sign out. The
  right column spans every left row; the last left row is 1fr so the left
  cards never spread apart when the right column is taller.
*/
export default async function AccountPage() {
  const t = await getTranslations("seller.account");
  const tc = await getTranslations("common");
  const tPlan = await getTranslations("tenancy.plan");
  const tCredits = await getTranslations("tenancy.credits");
  const tEval = await getTranslations("eval.nav");
  const locale = await getLocale();
  const [ctx, session, settings, credits] = await Promise.all([
    getTenantContext(),
    readSession(),
    getSettingsData(),
    getCredits(),
  ]);
  if (!ctx.ok || !session) return null;

  const number = new Intl.NumberFormat(locale);
  const name = ctx.data.displayName;
  const email = ctx.data.email ?? session.email;
  const role = ctx.data.roles[0];
  const facts: Array<[string, string]> = [
    [t("shop"), ctx.data.tenant.displayName],
    ...(role ? [[t("role"), t(`roles.${role}`)] as [string, string]] : []),
    [t("signInMethod"), t(`provider.${session.provider}`)],
  ];
  const shopLinks = SETTINGS_MENU.filter(
    (item) => item.id === "engines" || item.id === "health",
  );
  const trustItems = SETTINGS_MENU.filter((item) => TRUST_ITEMS.has(item.id));
  const left = "lg:col-span-5 lg:col-start-1";

  return (
    <PageContainer className="pb-24 md:pb-6">
      <PageHeader title={t("title")} description={t("subtitle")} />
      <div className="grid grid-cols-1 items-start gap-6 lg:grid-cols-12 lg:grid-rows-[auto_auto_auto_auto_1fr] lg:gap-x-8">
        <section aria-labelledby="account-profile-title" className={left}>
          <h2
            id="account-profile-title"
            className="px-1 pb-2 text-caption font-semibold text-neutral-fg3"
          >
            {t("profile")}
          </h2>
          <Card className="p-4 md:p-5">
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
        </section>

        <Card className={`p-4 md:p-5 ${left}`}>
          <section aria-labelledby="account-plan-title">
            <div className="flex items-center justify-between gap-3">
              <h2
                id="account-plan-title"
                className="text-caption font-semibold text-neutral-fg3"
              >
                {t("planCredits")}
              </h2>
              <span
                className={badgeVariants({
                  appearance: "tint",
                  color: "neutral",
                })}
              >
                <span className="sr-only">{t("plan")}: </span>
                {tPlan(ctx.data.tenant.plan)}
              </span>
            </div>
            {credits.ok ? (
              <dl className="mt-3 flex flex-wrap items-end gap-x-8 gap-y-3">
                <div className="flex flex-col gap-0.5">
                  <dt className="inline-flex items-center gap-1.5 text-caption text-neutral-fg3">
                    <Coins
                      aria-hidden
                      strokeWidth={ICON_STROKE}
                      className="size-4"
                    />
                    {tCredits("available")}
                  </dt>
                  <dd className="font-display metric text-title1 font-extrabold text-neutral-fg1">
                    {number.format(credits.data.available)}
                  </dd>
                </div>
                {credits.data.reserved > 0 ? (
                  <div className="flex flex-col gap-0.5 pb-1.5">
                    <dt className="sr-only">{t("held")}</dt>
                    <dd className="text-caption text-neutral-fg3">
                      {tCredits("reserved", { count: credits.data.reserved })}
                    </dd>
                  </div>
                ) : null}
              </dl>
            ) : (
              <p role="alert" className="mt-3 text-body text-neutral-fg2">
                {tCredits("loadError")}
              </p>
            )}
            <p className="mt-2 text-caption text-neutral-fg3">
              {t("creditsHint")}
            </p>
          </section>
        </Card>

        <div className="flex min-w-0 flex-col gap-6 lg:col-span-7 lg:col-start-6 lg:row-span-5 lg:row-start-1">
          <SettingsGroup id="shop" title={t("groups.shop")}>
            {settings.ok ? (
              <li>
                <SettingsForm
                  settings={settings.data.tenant.settings}
                  canEdit={settings.data.canEdit}
                  demo={settings.data.demo}
                />
              </li>
            ) : null}
            {shopLinks.map((item) => (
              <LinkRow
                key={item.id}
                href={item.href}
                icon={item.icon}
                label={t(item.labelKey)}
                hint={t(item.hintKey)}
              />
            ))}
          </SettingsGroup>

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
        </div>

        <div className={left}>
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
        </div>

        <div className={left}>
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
      </div>
    </PageContainer>
  );
}
