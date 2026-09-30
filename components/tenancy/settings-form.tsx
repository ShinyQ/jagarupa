"use client";

import { useId, useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";

import { ChevronRight, ImageIcon } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { updateTenantSettings } from "@/lib/actions/tenancy/settings.actions";
import type {
  Locale,
  TenantSettings,
} from "@/lib/actions/tenancy/tenancy.types";
import { localizeError } from "@/lib/i18n/error-message";
import { LOCALES } from "@/lib/i18n/locale";
import { ENGINE_SETTINGS_HREF } from "@/lib/nav/seller-menu";

/**
 * Tenant settings (US6). Demo sessions see the form with a view-only notice;
 * a save attempt is refused with `DEMO_READ_ONLY` by the web tier. Image
 * engine settings have a single home on /app/settings/engines (005).
 */
export function SettingsForm({
  settings,
  canEdit,
  demo,
}: {
  settings: TenantSettings;
  canEdit: boolean;
  demo: boolean;
}) {
  const t = useTranslations("tenancy.settings");
  const tLang = useTranslations("common.language");
  const tc = useTranslations("common");
  const te = useTranslations("errors");
  const ids = useId();
  const [locale, setLocale] = useState<Locale>(settings.locale);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [saved, setSaved] = useState(false);
  const [pending, startTransition] = useTransition();
  const locked = !canEdit && !demo;

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSaved(false);
    startTransition(async () => {
      const result = await updateTenantSettings({ locale });
      if (!result.ok) {
        setError(result.error);
        return;
      }
      setSaved(true);
    });
  }

  return (
    <div className="flex flex-col gap-4">
      <Card interactive className="p-0">
        <Link
          href={ENGINE_SETTINGS_HREF}
          className="flex min-h-14 items-center gap-3 rounded-lg px-4 py-3 outline-hidden focus-ring"
        >
          <ImageIcon
            aria-hidden
            strokeWidth={1.5}
            className="size-5 shrink-0 text-brand-foreground"
          />
          <span className="min-w-0 flex-1">
            <span className="block text-body font-semibold text-neutral-fg1">
              {t("enginesLink")}
            </span>
            <span className="block text-caption text-neutral-fg3">
              {t("enginesHint")}
            </span>
          </span>
          <ChevronRight
            aria-hidden
            strokeWidth={1.5}
            className="size-4 shrink-0 text-neutral-fg3"
          />
        </Link>
      </Card>

      <Card className="p-4 sm:p-5">
        {demo ? (
          <MessageBar intent="info" className="mb-4">
            {t("demoNotice")}
          </MessageBar>
        ) : null}
        {locked ? (
          <MessageBar intent="info" className="mb-4">
            {t("noPermission")}
          </MessageBar>
        ) : null}
        <form onSubmit={submit} className="flex flex-col gap-5">
          <fieldset className="flex flex-col gap-1">
            <legend className="text-body font-semibold text-neutral-fg1">
              {t("locale")}
            </legend>
            <p className="text-caption text-neutral-fg3">{t("localeHint")}</p>
            <div className="mt-1 flex flex-col">
              {LOCALES.map((option) => {
                const id = `${ids}-locale-${option}`;
                return (
                  <label
                    key={option}
                    htmlFor={id}
                    className="flex min-h-11 cursor-pointer items-center gap-3 rounded-sm px-1 text-body text-neutral-fg1 hover:bg-subtle-hover"
                  >
                    <input
                      id={id}
                      type="radio"
                      name={`${ids}-locale`}
                      value={option}
                      className="size-5 accent-primary focus-ring"
                      checked={locale === option}
                      disabled={locked || pending}
                      onChange={() => {
                        setSaved(false);
                        setLocale(option);
                      }}
                    />
                    <span lang={option}>{tLang(option)}</span>
                  </label>
                );
              })}
            </div>
          </fieldset>

          {error ? (
            <MessageBar intent="error" layout="multiline">
              {localizeError(te, error)}
            </MessageBar>
          ) : null}
          {saved ? <MessageBar intent="success">{t("saved")}</MessageBar> : null}

          {!locked ? (
            <Button
              type="submit"
              variant="primary"
              size="lg"
              disabled={pending}
              className="min-h-11 w-full sm:w-auto sm:self-start"
            >
              {pending ? tc("saving") : tc("save")}
            </Button>
          ) : null}
        </form>
      </Card>
    </div>
  );
}
