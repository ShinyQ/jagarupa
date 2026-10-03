"use client";

import { useId, useState, useTransition } from "react";

import { useTranslations } from "next-intl";

import { badgeVariants } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { updateEngineSettings } from "@/lib/actions/images/settings.actions";
import type { TenantSettings } from "@/lib/actions/tenancy/tenancy.types";
import { localizeError } from "@/lib/i18n/error-message";
import type { ImageEngine, ImageEngineList } from "@/lib/types/images";
import { cn } from "@/lib/utils";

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
  const { engineLabel, creditsText } = useEngineText();
  const ids = useId();
  const byId = new Map(catalog.items.map((engine) => [engine.id, engine]));

  const [allowed, setAllowed] = useState<string[]>(() =>
    settings.imageEnginesAllowed.filter((id) => byId.has(id)),
  );
  const [defaultEngine, setDefaultEngine] = useState<string>(() =>
    isUsable(
      byId.get(settings.imageEngineDefault),
      settings.imageEnginesAllowed,
    )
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

  const optionClass = (selected: boolean) =>
    cn(
      "flex cursor-pointer gap-3 rounded-lg border bg-card p-3 text-body text-neutral-fg1 transition-colors duration-150 ease-jr motion-reduce:transition-none",
      selected
        ? "border-primary outline-2 -outline-offset-3 outline-primary"
        : "border-neutral-stroke2 hover:bg-subtle-hover",
      disabled && "cursor-default",
    );

  const costPill = (engine: ImageEngine) =>
    engine.estimate ? (
      <span
        className={badgeVariants({
          appearance: "tint",
          color: "neutral",
          size: "lg",
        })}
      >
        {t("costPill", { credits: creditsText(engine.estimate.credits) })}
      </span>
    ) : null;

  return (
    <form onSubmit={submit} className="flex flex-col gap-4">
      {catalog.settingsNotice ? (
        <MessageBar intent="warning" layout="multiline">
          {t(`notice.${catalog.settingsNotice}`)}
        </MessageBar>
      ) : null}
      {demo ? <MessageBar intent="info">{t("demoNotice")}</MessageBar> : null}
      {locked ? <MessageBar intent="info">{t("ownerOnly")}</MessageBar> : null}

      <Card className="p-4 md:p-5">
        <fieldset className="flex flex-col gap-1">
          <legend className="text-subtitle text-neutral-fg1">
            {t("defaultLabel")}
          </legend>
          <p className="text-caption text-neutral-fg3">{t("defaultHint")}</p>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {defaultChoices.map((engine) => {
              const id = `${ids}-default-${engine.id}`;
              const selected = defaultEngine === engine.id;
              return (
                <label
                  key={engine.id}
                  htmlFor={id}
                  className={optionClass(selected)}
                >
                  <input
                    id={id}
                    type="radio"
                    name={`${ids}-default`}
                    value={engine.id}
                    className="mt-0.5 size-5 shrink-0 accent-primary focus-ring"
                    checked={selected}
                    disabled={disabled}
                    onChange={() => {
                      setSaved(false);
                      setDefaultEngine(engine.id);
                    }}
                  />
                  <span className="flex min-w-0 flex-1 flex-col gap-2">
                    <span className="font-semibold">
                      {engineLabel(engine.id, engine.labelKey)}
                    </span>
                    <span className="flex flex-wrap gap-1.5">
                      <EngineBadges speed={engine.speedBadge} badges={[]} />
                      {costPill(engine)}
                    </span>
                  </span>
                </label>
              );
            })}
          </div>
        </fieldset>
      </Card>

      <Card className="p-4 md:p-5">
        <fieldset className="flex flex-col gap-1">
          <legend className="text-subtitle text-neutral-fg1">
            {t("allowedLabel")}
          </legend>
          <p className="text-caption text-neutral-fg3">{t("allowedHint")}</p>
          <ul className="mt-3 grid gap-2 lg:grid-cols-2">
            {catalog.items.map((engine) => {
              const id = `${ids}-allowed-${engine.id}`;
              const notesId = `${id}-notes`;
              const isDefault = engine.id === defaultEngine && defaultValid;
              const checked = allowed.includes(engine.id);
              return (
                <li key={engine.id} className="flex">
                  <label
                    htmlFor={id}
                    className={cn(optionClass(checked), "w-full")}
                  >
                    <input
                      id={id}
                      type="checkbox"
                      className="mt-0.5 size-5 shrink-0 accent-primary focus-ring"
                      checked={checked}
                      disabled={disabled}
                      aria-describedby={notesId}
                      onChange={(e) =>
                        toggleAllowed(engine.id, e.target.checked)
                      }
                    />
                    <span className="flex min-w-0 flex-1 flex-col gap-2">
                      <span className="flex flex-wrap items-center gap-2">
                        <span className="flex-1 font-semibold">
                          {engineLabel(engine.id, engine.labelKey)}
                        </span>
                        {isDefault ? (
                          <span
                            className={badgeVariants({
                              appearance: "tint",
                              color: "brand",
                            })}
                          >
                            {t("isDefault")}
                          </span>
                        ) : null}
                      </span>
                      <span id={notesId} className="flex flex-col gap-2">
                        <span className="flex flex-wrap gap-1.5">
                          <EngineBadges
                            speed={engine.speedBadge}
                            badges={engine.capabilityBadges}
                          />
                          {costPill(engine)}
                        </span>
                        <span className="text-caption text-neutral-fg3">
                          {t(`availability.${engine.availability}`)}
                          {engine.parityStatus === "unmeasured"
                            ? `. ${t("parity.unmeasured")}`
                            : null}
                        </span>
                      </span>
                    </span>
                  </label>
                </li>
              );
            })}
          </ul>
        </fieldset>
      </Card>

      {catalog.autoFallbackPlatform ? (
        <Card className="p-4 md:p-5">
          <FallbackToggle
            checked={autoFallback}
            disabled={disabled}
            onCheckedChange={(checked) => {
              setSaved(false);
              setAutoFallback(checked);
            }}
          />
        </Card>
      ) : null}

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
            disabled={pending || allowed.length === 0 || !defaultValid}
            className="w-full md:w-auto"
          >
            {pending ? tc("saving") : tc("save")}
          </Button>
        </div>
      ) : null}
    </form>
  );
}
