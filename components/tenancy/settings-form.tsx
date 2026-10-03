"use client";

import { useId, useState, useTransition } from "react";

import { Languages } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { updateTenantSettings } from "@/lib/actions/tenancy/settings.actions";
import type {
  Locale,
  TenantSettings,
} from "@/lib/actions/tenancy/tenancy.types";
import { localizeError } from "@/lib/i18n/error-message";
import { LOCALES } from "@/lib/i18n/locale";
import { cn } from "@/lib/utils";

/**
 * Shop language (US6) as an inline section of the Account "Shop" group, with
 * its own save action. Demo sessions see the form with a view-only caption;
 * a save is refused with `DEMO_READ_ONLY` by the web tier. Image engines have
 * their own page (/app/settings/engines, 005).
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
  const dirty = locale !== settings.locale;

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

  const note = locked ? t("noPermission") : demo ? t("demoNotice") : null;

  return (
    <form onSubmit={submit} className="flex flex-col gap-3 px-4 py-3">
      <fieldset>
        <legend className="w-full">
          <span className="flex items-center gap-3">
            <span
              aria-hidden
              className="flex size-9 shrink-0 items-center justify-center rounded-md bg-neutral-bg3 text-neutral-fg1"
            >
              <Languages strokeWidth={ICON_STROKE} className="size-[18px]" />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block text-body font-semibold text-neutral-fg1">
                {t("locale")}
              </span>
              <span className="block text-caption text-neutral-fg3">
                {t("localeHint")}
              </span>
            </span>
          </span>
        </legend>
        <div className="mt-3 grid grid-cols-2 gap-2 sm:pl-12">
          {LOCALES.map((option) => {
            const id = `${ids}-locale-${option}`;
            const checked = locale === option;
            return (
              <label
                key={option}
                htmlFor={id}
                className={cn(
                  "flex min-h-11 cursor-pointer items-center gap-2.5 rounded-md border px-3 text-body text-neutral-fg1 transition-colors duration-150 ease-jr motion-reduce:transition-none",
                  checked
                    ? "border-primary bg-brand-subtle"
                    : "border-neutral-stroke2 hover:bg-subtle-hover",
                  (locked || pending) && "cursor-default",
                )}
              >
                <input
                  id={id}
                  type="radio"
                  name={`${ids}-locale`}
                  value={option}
                  className="size-5 shrink-0 accent-primary focus-ring"
                  checked={checked}
                  disabled={locked || pending}
                  onChange={() => {
                    setSaved(false);
                    setLocale(option);
                  }}
                />
                <span lang={option} className="min-w-0 font-semibold">
                  {tLang(option)}
                </span>
              </label>
            );
          })}
        </div>
      </fieldset>

      {error ? (
        <MessageBar intent="error" layout="multiline" className="sm:ml-12">
          {localizeError(te, error)}
        </MessageBar>
      ) : null}

      <div className="flex flex-wrap items-center justify-end gap-x-3 gap-y-2 sm:pl-12">
        <p
          role="status"
          className={cn(
            "min-w-0 flex-1 text-caption",
            saved ? "text-status-success-fg" : "text-neutral-fg3",
          )}
        >
          {saved ? t("saved") : note}
        </p>
        {!locked ? (
          <Button
            type="submit"
            variant={dirty ? "primary" : "outline"}
            disabled={pending}
          >
            {pending ? tc("saving") : tc("save")}
          </Button>
        ) : null}
      </div>
    </form>
  );
}
