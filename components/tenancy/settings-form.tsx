"use client";

import { useId, useState, useTransition } from "react";

import Link from "next/link";

import { ChevronRight, ImageIcon } from "lucide-react";
import { useTranslations } from "next-intl";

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
import { cn } from "@/lib/utils";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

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
    <div className="flex flex-col gap-6">
      <Link
        href={ENGINE_SETTINGS_HREF}
        className="flex min-h-14 items-center gap-3 rounded-lg border border-neutral-stroke2 bg-card px-4 py-2 outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover active:bg-subtle-pressed motion-reduce:transition-none"
      >
        <span
          aria-hidden
          className="flex size-9 shrink-0 items-center justify-center rounded-md bg-neutral-bg3 text-neutral-fg1"
        >
          <ImageIcon strokeWidth={ICON_STROKE} className="size-[18px]" />
        </span>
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
          strokeWidth={ICON_STROKE}
          className="size-4 shrink-0 text-neutral-fg3"
        />
      </Link>

      <form onSubmit={submit} className="flex flex-col gap-4">
        {demo ? <MessageBar intent="info">{t("demoNotice")}</MessageBar> : null}
        {locked ? (
          <MessageBar intent="info">{t("noPermission")}</MessageBar>
        ) : null}

        <Card className="p-4 md:p-5">
          <fieldset className="flex flex-col gap-1">
            <legend className="text-subtitle text-neutral-fg1">
              {t("locale")}
            </legend>
            <p className="text-caption text-neutral-fg3">{t("localeHint")}</p>
            <div className="mt-3 grid gap-2 sm:grid-cols-2">
              {LOCALES.map((option) => {
                const id = `${ids}-locale-${option}`;
                const checked = locale === option;
                return (
                  <label
                    key={option}
                    htmlFor={id}
                    className={cn(
                      "flex min-h-12 cursor-pointer items-center gap-3 rounded-md border px-3 text-body text-neutral-fg1 transition-colors duration-150 ease-jr motion-reduce:transition-none",
                      checked
                        ? "border-primary bg-brand-subtle outline-2 -outline-offset-3 outline-primary"
                        : "border-neutral-stroke2 hover:bg-subtle-hover",
                    )}
                  >
                    <input
                      id={id}
                      type="radio"
                      name={`${ids}-locale`}
                      value={option}
                      className="size-5 accent-primary focus-ring"
                      checked={checked}
                      disabled={locked || pending}
                      onChange={() => {
                        setSaved(false);
                        setLocale(option);
                      }}
                    />
                    <span lang={option} className="font-semibold">
                      {tLang(option)}
                    </span>
                  </label>
                );
              })}
            </div>
          </fieldset>
        </Card>

        {error ? (
          <MessageBar intent="error" layout="multiline">
            {localizeError(te, error)}
          </MessageBar>
        ) : null}
        {saved ? <MessageBar intent="success">{t("saved")}</MessageBar> : null}

        {!locked ? (
          <div className="sticky bottom-[calc(3.5rem+env(safe-area-inset-bottom))] z-20 -mx-4 flex justify-end border-t border-neutral-stroke2 bg-card px-4 pt-4 pb-3 md:bottom-0 md:mx-0 md:rounded-lg md:border md:p-3">
            <Button
              type="submit"
              variant="primary"
              size="lg"
              disabled={pending}
              className="w-full md:w-auto"
            >
              {pending ? tc("saving") : tc("save")}
            </Button>
          </div>
        ) : null}
      </form>
    </div>
  );
}
