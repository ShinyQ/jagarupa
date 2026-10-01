import { getTranslations } from "next-intl/server";

import { LanguageToggle } from "@/components/layout/language-toggle";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { BrandMark } from "@/components/seller/brand-mark";
import { MessageBar } from "@/components/ui/message-bar";
import { isEntraConfigured } from "@/lib/auth/entra";
import { isPasswordLoginEnabled } from "@/lib/auth/password";
import { isDemoLoginEnabled } from "@/lib/demo/demo.config";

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
  const divider = (
    <div className="flex items-center gap-3 text-caption text-neutral-fg3">
      <span aria-hidden className="h-px flex-1 bg-neutral-stroke2" />
      {t("login.or")}
      <span aria-hidden className="h-px flex-1 bg-neutral-stroke2" />
    </div>
  );

  return (
    <div className="flex min-h-dvh flex-col bg-canvas text-neutral-fg1">
      <div className="flex items-center justify-end gap-2 px-3 py-2">
        <LanguageToggle />
        <ThemeToggle appearance="subtle" />
      </div>
      <main className="flex flex-1 items-start justify-center px-4 pt-4 pb-10 sm:items-center sm:pt-0">
        <div className="w-full max-w-[420px] rounded-lg border border-neutral-stroke2 bg-card p-6 motion-safe:animate-login-enter sm:p-8">
          <div className="flex items-center gap-2">
            <BrandMark />
            <span className="text-subtitle font-semibold">
              {tc("appName")}
            </span>
          </div>
          <h1 className="mt-6 text-title2 font-semibold">
            {t("login.title")}
          </h1>
          <p className="mt-1 text-body text-neutral-fg2">
            {t("login.subtitle")}
          </p>

          {errorKey ? (
            <MessageBar intent="error" className="mt-4">
              {t(`loginErrors.${errorKey}`)}
            </MessageBar>
          ) : null}

          <div className="mt-6 flex flex-col gap-3">
            {entraEnabled ? (
              <MicrosoftSignInLink label={t("login.microsoft")} />
            ) : (
              <MessageBar intent="info">
                {t("login.microsoftUnavailable")}
              </MessageBar>
            )}

            {passwordEnabled ? (
              <>
                {divider}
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
              </>
            ) : null}

            {demoEnabled ? (
              <>
                {divider}
                <DemoSignInButton
                  label={t("login.demo")}
                  pendingLabel={t("login.signingIn")}
                  variant={passwordEnabled ? "outline" : "primary"}
                />
                <p className="text-caption text-neutral-fg2">
                  {t("login.demoHint")}
                </p>
              </>
            ) : null}
          </div>

          <p className="mt-6 border-t border-neutral-stroke2 pt-4 text-caption text-neutral-fg3">
            {t("login.processingNotice")}
          </p>
        </div>
      </main>
    </div>
  );
}
