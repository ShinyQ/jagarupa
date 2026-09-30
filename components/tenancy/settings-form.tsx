"use client";

import { useId, useState, useTransition } from "react";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { updateTenantSettings } from "@/lib/actions/tenancy/settings.actions";
import type {
  ImageEngine,
  Locale,
  TenantSettings,
} from "@/lib/actions/tenancy/tenancy.types";
import { localizeError } from "@/lib/i18n/error-message";
import { LOCALES } from "@/lib/i18n/locale";

/**
 * Tenant settings (US6). Demo sessions see the form with a view-only notice;
 * a save attempt is refused with `DEMO_READ_ONLY` by the web tier.
 */
export function SettingsForm({
  settings,
  engines,
  canEdit,
  demo,
}: {
  settings: TenantSettings;
  engines: ImageEngine[];
  canEdit: boolean;
  demo: boolean;
}) {
  const t = useTranslations("tenancy.settings");
  const tLang = useTranslations("common.language");
  const tc = useTranslations("common");
  const te = useTranslations("errors");
  const tRoot = useTranslations();
  const ids = useId();
  const [defaultEngine, setDefaultEngine] = useState(
    settings.imageEngineDefault,
  );
  const [allowed, setAllowed] = useState<string[]>(
    settings.imageEnginesAllowed,
  );
  const [locale, setLocale] = useState<Locale>(settings.locale);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [saved, setSaved] = useState(false);
  const [pending, startTransition] = useTransition();
  const locked = !canEdit && !demo;

  function engineLabel(engine: ImageEngine) {
    return tRoot.has(engine.labelKey) ? tRoot(engine.labelKey) : engine.id;
  }

  function toggleAllowed(id: string, checked: boolean) {
    setSaved(false);
    setAllowed((prev) =>
      checked ? [...new Set([...prev, id])] : prev.filter((x) => x !== id),
    );
  }

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSaved(false);
    startTransition(async () => {
      const result = await updateTenantSettings({
        imageEngineDefault: defaultEngine,
        imageEnginesAllowed: allowed,
        locale,
      });
      if (!result.ok) {
        setError(result.error);
        return;
      }
      setSaved(true);
    });
  }

  const fieldClass =
    "min-h-11 w-full rounded-sm border border-neutral-stroke1 bg-card px-3 text-body text-neutral-fg1 outline-hidden focus-ring hover:border-border-strong disabled:bg-neutral-bg3";

  return (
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
        <div className="flex flex-col gap-1">
          <label
            htmlFor={`${ids}-default`}
            className="text-body font-semibold text-neutral-fg1"
          >
            {t("defaultEngine")}
          </label>
          <p id={`${ids}-default-hint`} className="text-caption text-neutral-fg3">
            {t("defaultEngineHint")}
          </p>
          <select
            id={`${ids}-default`}
            aria-describedby={`${ids}-default-hint`}
            value={defaultEngine}
            disabled={locked || pending}
            onChange={(e) => {
              setSaved(false);
              setDefaultEngine(e.target.value);
            }}
            className={fieldClass}
          >
            {engines.map((engine) => (
              <option key={engine.id} value={engine.id}>
                {engine.preview
                  ? `${engineLabel(engine)} (${t("preview")})`
                  : engineLabel(engine)}
              </option>
            ))}
          </select>
        </div>

        <fieldset className="flex flex-col gap-1">
          <legend className="text-body font-semibold text-neutral-fg1">
            {t("allowedEngines")}
          </legend>
          <p className="text-caption text-neutral-fg3">
            {t("allowedEnginesHint")}
          </p>
          <ul className="mt-1 flex flex-col">
            {engines.map((engine) => {
              const id = `${ids}-allowed-${engine.id}`;
              return (
                <li key={engine.id}>
                  <label
                    htmlFor={id}
                    className="flex min-h-11 cursor-pointer items-center gap-3 rounded-sm px-1 text-body text-neutral-fg1 hover:bg-subtle-hover"
                  >
                    <input
                      id={id}
                      type="checkbox"
                      className="size-5 accent-primary focus-ring"
                      checked={allowed.includes(engine.id)}
                      disabled={locked || pending}
                      onChange={(e) => toggleAllowed(engine.id, e.target.checked)}
                    />
                    <span className="flex-1">{engineLabel(engine)}</span>
                    {engine.preview ? (
                      <span className="rounded-sm border border-neutral-stroke1 px-1.5 text-caption text-neutral-fg2">
                        {t("preview")}
                      </span>
                    ) : null}
                  </label>
                </li>
              );
            })}
          </ul>
        </fieldset>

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
            disabled={pending || allowed.length === 0}
            className="min-h-11 w-full sm:w-auto sm:self-start"
          >
            {pending ? tc("saving") : tc("save")}
          </Button>
        ) : null}
      </form>
    </Card>
  );
}
