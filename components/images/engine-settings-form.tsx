"use client";

import { useId, useState, useTransition } from "react";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { updateEngineSettings } from "@/lib/actions/images/settings.actions";
import type { TenantSettings } from "@/lib/actions/tenancy/tenancy.types";
import { localizeError } from "@/lib/i18n/error-message";
import type { ImageEngine, ImageEngineList } from "@/lib/types/images";

import { EngineBadges } from "./engine-badges";
import { FallbackToggle } from "./fallback-toggle";
import { useEngineText } from "./use-engine-text";

function isUsable(engine: ImageEngine | undefined, allowed: readonly string[]) {
  return (
    engine !== undefined &&
    engine.availability === "available" &&
    allowed.includes(engine.id)
  );
}

/**
 * Engine settings (US5, FR-011 to FR-013): the whole offered catalog with
 * allowed checkboxes, a default among allowed and available engines,
 * availability and parity notes and the fallback consent. Owner only; demo
 * sessions see a view-only notice and a save is refused with DEMO_READ_ONLY.
 */
export function EngineSettingsForm({
  catalog,
  settings,
  canEdit,
  demo,
}: {
  catalog: ImageEngineList;
  settings: TenantSettings;
  canEdit: boolean;
  demo: boolean;
}) {
  const t = useTranslations("images.settings");
  const tc = useTranslations("common");
  const te = useTranslations("errors");
  const { engineLabel } = useEngineText();
  const ids = useId();
  const byId = new Map(catalog.items.map((engine) => [engine.id, engine]));

  const [allowed, setAllowed] = useState<string[]>(() =>
    settings.imageEnginesAllowed.filter((id) => byId.has(id)),
  );
  const [defaultEngine, setDefaultEngine] = useState<string>(() =>
    isUsable(byId.get(settings.imageEngineDefault), settings.imageEnginesAllowed)
      ? settings.imageEngineDefault
      : catalog.effectiveDefault,
  );
  const [autoFallback, setAutoFallback] = useState(
    settings.imageAutoFallback ?? catalog.autoFallback,
  );
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [saved, setSaved] = useState(false);
  const [pending, startTransition] = useTransition();
  const locked = !canEdit && !demo;
  const disabled = locked || pending;

  const defaultChoices = catalog.items.filter((engine) =>
    isUsable(engine, allowed),
  );
  const defaultValid = defaultChoices.some((e) => e.id === defaultEngine);

  function toggleAllowed(id: string, checked: boolean) {
    setSaved(false);
    const next = checked
      ? [...new Set([...allowed, id])]
      : allowed.filter((x) => x !== id);
    setAllowed(next);
    if (!checked && id === defaultEngine) {
      const fallback = catalog.items.find((engine) => isUsable(engine, next));
      if (fallback) setDefaultEngine(fallback.id);
    }
  }

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSaved(false);
    startTransition(async () => {
      const result = await updateEngineSettings({
        imageEngineDefault: defaultEngine,
        imageEnginesAllowed: allowed,
        imageAutoFallback: autoFallback,
      });
      if (!result.ok) {
        setError(result.error);
        return;
      }
      setSaved(true);
    });
  }

  return (
    <Card className="p-4 sm:p-5">
      {catalog.settingsNotice ? (
        <MessageBar intent="warning" layout="multiline" className="mb-4">
          {t(`notice.${catalog.settingsNotice}`)}
        </MessageBar>
      ) : null}
      {demo ? (
        <MessageBar intent="info" className="mb-4">
          {t("demoNotice")}
        </MessageBar>
      ) : null}
      {locked ? (
        <MessageBar intent="info" className="mb-4">
          {t("ownerOnly")}
        </MessageBar>
      ) : null}
      <form onSubmit={submit} className="flex flex-col gap-5">
        <fieldset className="flex flex-col gap-1">
          <legend className="text-body font-semibold text-neutral-fg1">
            {t("defaultLabel")}
          </legend>
          <p className="text-caption text-neutral-fg3">{t("defaultHint")}</p>
          <div className="mt-1 flex flex-col">
            {defaultChoices.map((engine) => {
              const id = `${ids}-default-${engine.id}`;
              return (
                <label
                  key={engine.id}
                  htmlFor={id}
                  className="flex min-h-11 cursor-pointer items-center gap-3 rounded-sm px-1 text-body text-neutral-fg1 hover:bg-subtle-hover"
                >
                  <input
                    id={id}
                    type="radio"
                    name={`${ids}-default`}
                    value={engine.id}
                    className="size-5 accent-primary focus-ring"
                    checked={defaultEngine === engine.id}
                    disabled={disabled}
                    onChange={() => {
                      setSaved(false);
                      setDefaultEngine(engine.id);
                    }}
                  />
                  <span>{engineLabel(engine.id, engine.labelKey)}</span>
                </label>
              );
            })}
          </div>
        </fieldset>

        <fieldset className="flex flex-col gap-1">
          <legend className="text-body font-semibold text-neutral-fg1">
            {t("allowedLabel")}
          </legend>
          <p className="text-caption text-neutral-fg3">{t("allowedHint")}</p>
          <ul className="mt-1 flex flex-col divide-y divide-neutral-stroke2">
            {catalog.items.map((engine) => {
              const id = `${ids}-allowed-${engine.id}`;
              const notesId = `${id}-notes`;
              const isDefault = engine.id === defaultEngine && defaultValid;
              return (
                <li key={engine.id} className="flex flex-col gap-2 py-2">
                  <label
                    htmlFor={id}
                    className="flex min-h-11 cursor-pointer items-center gap-3 rounded-sm px-1 text-body text-neutral-fg1 hover:bg-subtle-hover"
                  >
                    <input
                      id={id}
                      type="checkbox"
                      className="size-5 accent-primary focus-ring"
                      checked={allowed.includes(engine.id)}
                      disabled={disabled}
                      aria-describedby={notesId}
                      onChange={(e) => toggleAllowed(engine.id, e.target.checked)}
                    />
                    <span className="flex-1 font-semibold">
                      {engineLabel(engine.id, engine.labelKey)}
                    </span>
                    {isDefault ? (
                      <span className="rounded-sm border border-primary px-1.5 text-caption text-brand-foreground">
                        {t("isDefault")}
                      </span>
                    ) : null}
                  </label>
                  <div id={notesId} className="flex flex-col gap-1.5 pl-9">
                    <EngineBadges
                      speed={engine.speedBadge}
                      badges={engine.capabilityBadges}
                    />
                    <p className="text-caption text-neutral-fg2">
                      {t(`availability.${engine.availability}`)}
                      {engine.parityStatus === "unmeasured"
                        ? `. ${t("parity.unmeasured")}`
                        : null}
                    </p>
                  </div>
                </li>
              );
            })}
          </ul>
        </fieldset>

        {catalog.autoFallbackPlatform ? (
          <FallbackToggle
            checked={autoFallback}
            disabled={disabled}
            onCheckedChange={(checked) => {
              setSaved(false);
              setAutoFallback(checked);
            }}
          />
        ) : null}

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
            disabled={pending || allowed.length === 0 || !defaultValid}
            className="min-h-11 w-full sm:w-auto sm:self-start"
          >
            {pending ? tc("saving") : tc("save")}
          </Button>
        ) : null}
      </form>
    </Card>
  );
}
