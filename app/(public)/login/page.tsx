import { getTranslations } from "next-intl/server";

import { Lock, Share2, ShieldCheck } from "lucide-react";

import { LanguageToggle } from "@/components/layout/language-toggle";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { DemoTile } from "@/components/public/state-page";
import { BrandLockup } from "@/components/seller/brand-mark";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { MessageBar } from "@/components/ui/message-bar";
import { isEntraConfigured } from "@/lib/auth/entra";
import { isPasswordLoginEnabled } from "@/lib/auth/password";
import { isDemoLoginEnabled } from "@/lib/demo/demo.config";
import { cn } from "@/lib/utils";

import {
  DemoSignInButton,
  MicrosoftSignInLink,
  PasswordSignInForm,
} from "./login-client";

const LOGIN_ERRORS = new Set([
  "generic",
  "access_denied",
  "invalid_state",
  "missing_code",
  "token_exchange_failed",
  "unverified_email",
  "demo_failed",
  "entra_unavailable",
  "invalid_credentials",
  "rate_limited",
  "password_unavailable",
  "password_failed",
]);

export async function generateMetadata() {
  const t = await getTranslations("auth.login");
  return { title: t("title") };
}

/** Sign-in (FR-004, FR-005a): Microsoft (Entra ID), seeded email + password and demo, language toggle, processing notice. */
export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ error?: string | string[] }>;
}) {
  const t = await getTranslations("auth");
  const tc = await getTranslations("common");
  const { error } = await searchParams;
  const errorKey =
    typeof error === "string"
      ? LOGIN_ERRORS.has(error)
        ? error
        : "generic"
      : null;
  const demoEnabled = isDemoLoginEnabled();
  const entraEnabled = isEntraConfigured();
  const passwordEnabled = isPasswordLoginEnabled();
  const proofs = [
    { icon: Lock, label: t("login.panel.proofPixels") },
    { icon: ShieldCheck, label: t("login.panel.proofRules") },
    { icon: Share2, label: t("login.panel.proofShare") },
  ];
  // Fictional demo-shop results (Bu Sari), labeled as examples on the panel.
  // Plain img on purpose: the tiles are pre-sized 480x600 webp files (under
  // 60 KB) and next/image (even getImageProps) adds its ~5 KB client
  // component to this route's first-load JS.
  const examples = [
    { key: "shopee", src: "/login/demo-1.webp", stagger: "" },
    { key: "whatsapp", src: "/login/demo-2.webp", stagger: "md:mt-8" },
    { key: "instagram", src: "/login/demo-3.webp", stagger: "md:mt-4" },
  ] as const;

  return (
    <div className="flex min-h-dvh flex-col bg-card text-neutral-fg1 md:flex-row">
      {/* Clay promise panel: compact block on mobile, 55% column from md. */}
      <section
        aria-labelledby="login-promise"
        className="flex flex-col gap-5 bg-login-panel-bg px-5 pt-5 pb-6 text-login-panel-fg sm:px-8 md:w-[55%] md:shrink-0 md:gap-10 md:px-12 md:py-10 lg:px-16 lg:py-14"
      >
        <BrandLockup
          className="text-login-panel-fg"
          markClassName="rounded-[9px] outline-1 outline-login-panel-stroke"
        />
        <div className="flex flex-col gap-4 md:flex-1 md:justify-center md:gap-5">
          <h2
            id="login-promise"
            className="max-w-xl text-title1 break-words md:text-large-title"
          >
            {t("login.panel.headline")}
          </h2>
          <p className="hidden max-w-xl text-subtitle font-semibold md:block">
            {t("login.panel.body")}
          </p>
          <ul
            aria-label={t("login.panel.examplesLabel")}
            className="grid max-w-[17rem] grid-cols-3 items-start gap-2 md:mt-3 md:max-w-[36rem] md:gap-4"
          >
            {examples.map(({ key, src, stagger }, index) => (
              <li key={key} className={cn("min-w-0", stagger)}>
                <DemoTile tag={tc("exampleTag")}>
                  <img
                    src={src}
                    alt={t(`login.panel.examples.${key}Alt`)}
                    width={480}
                    height={600}
                    decoding="async"
                    fetchPriority={index === 0 ? "high" : "auto"}
                    className="absolute inset-0 size-full object-cover"
                  />
                </DemoTile>
                <p className="mt-2 hidden text-subtitle break-words md:block">
                  {t(`login.panel.examples.${key}`)}
                </p>
              </li>
            ))}
          </ul>
          <ul
            aria-label={t("login.panel.proofLabel")}
            className="mt-2 hidden flex-wrap gap-2 lg:flex"
          >
            {proofs.map(({ icon: Icon, label }) => (
              <li
                key={label}
                className="inline-flex min-h-10 items-center gap-2 rounded-full bg-clay-700 px-4 text-subtitle font-semibold"
              >
                <Icon
                  aria-hidden
                  strokeWidth={ICON_STROKE}
                  className="size-[18px]"
                />
                {label}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <div className="flex min-w-0 flex-1 flex-col bg-card">
        <div className="flex items-center justify-end gap-2 px-3 py-2">
          <LanguageToggle />
          <ThemeToggle appearance="subtle" />
        </div>
        <main className="flex flex-1 justify-center px-5 pt-2 pb-10 sm:px-8 md:items-center md:pt-0">
          <div className="w-full max-w-sm motion-safe:animate-login-enter">
            <h1 className="text-title2 text-neutral-fg1">
              {t("login.heading")}
            </h1>
            <p className="mt-1 text-body text-neutral-fg2">
              {t("login.subtitle")}
            </p>

            {errorKey ? (
              <MessageBar intent="error" className="mt-5">
                {t(`loginErrors.${errorKey}`)}
              </MessageBar>
            ) : null}

            <div className="mt-6 flex flex-col gap-4">
              {passwordEnabled ? (
                <>
                  <PasswordSignInForm
                    labels={{
                      title: t("login.passwordTitle"),
                      email: t("login.email"),
                      password: t("login.password"),
                      submit: t("login.passwordSubmit"),
                      pending: t("login.signingIn"),
                      hint: t("login.passwordHint"),
                    }}
                  />
                  <div className="flex items-center gap-3 text-caption text-neutral-fg3">
                    <span aria-hidden className="h-px flex-1 bg-neutral-stroke2" />
                    {t("login.or")}
                    <span aria-hidden className="h-px flex-1 bg-neutral-stroke2" />
                  </div>
                </>
              ) : null}

              {entraEnabled ? (
                <MicrosoftSignInLink label={t("login.microsoft")} />
              ) : (
                <p className="text-center text-caption text-neutral-fg2">
                  {t("login.microsoftUnavailable")}
                </p>
              )}

              {demoEnabled ? (
                <div className="flex flex-col gap-1">
                  <DemoSignInButton
                    label={t("login.demo")}
                    pendingLabel={t("login.signingIn")}
                    variant={
                      passwordEnabled || entraEnabled ? "subtle" : "primary"
                    }
                  />
                  <p className="text-center text-caption text-neutral-fg2">
                    {t("login.demoHint")}
                  </p>
                </div>
              ) : null}
            </div>

            <p className="mt-8 border-t border-neutral-stroke2 pt-4 text-caption text-neutral-fg3">
              {t("login.processingNotice")}
            </p>
          </div>
        </main>
      </div>
    </div>
  );
}
