"use client";

import { useId, useState, useTransition } from "react";

import { ChevronDown } from "lucide-react";
import { useTranslations } from "next-intl";

import { badgeVariants } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { MessageBar } from "@/components/ui/message-bar";
import { Switch } from "@/components/ui/switch";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { updateEngineSettings } from "@/lib/actions/images/settings.actions";
import type { TenantSettings } from "@/lib/actions/tenancy/tenancy.types";
import { localizeError } from "@/lib/i18n/error-message";
import type { ImageEngine, ImageEngineList } from "@/lib/types/images";
import { cn } from "@/lib/utils";

import { FallbackToggle } from "./fallback-toggle";
import { useEngineText } from "./use-engine-text";

function isUsable(engine: ImageEngine | undefined, allowed: readonly string[]) {
  return (
    engine !== undefined &&
    engine.availability === "available" &&
    allowed.includes(engine.id)
  );
}

const pill = badgeVariants({ appearance: "tint", color: "neutral" });

/**
 * Engine settings (US5, FR-011 to FR-013), spec 017 polish: the default is a
 * radio list of compact engine cards (name, one-line hint, speed and cost
 * pills) with the capabilities behind "Details"; only the chosen default
 * carries the clay outline. Allowed engines are switches, plus the fallback
 * consent. Owner only; the page shows the demo and owner-only notices, and a
 * demo save is refused with DEMO_READ_ONLY.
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
  const { t: tAll, engineLabel, badgeLabel, creditsText } = useEngineText();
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
  const [expanded, setExpanded] = useState<Set<string>>(() => new Set());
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

  function toggleDetails(id: string) {
    setExpanded((current) => {
      const next = new Set(current);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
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

  function hint(engine: ImageEngine): string | null {
    const slug = engine.labelKey.split(".").pop();
    const key = `engineHint.${slug}`;
    return slug && t.has(key) ? t(key) : null;
  }

  function availabilityText(engine: ImageEngine): string {
    const text = t(`availability.${engine.availability}`);
    return engine.parityStatus === "unmeasured"
      ? `${text}. ${t("parity.unmeasured")}`
      : text;
  }

  return (
    <form
      onSubmit={submit}
      className="grid grid-cols-1 items-start gap-6 lg:grid-cols-12 lg:gap-x-8"
    >
      {catalog.settingsNotice ? (
        <MessageBar
          intent="warning"
          layout="multiline"
          className="lg:col-span-12"
        >
          {t(`notice.${catalog.settingsNotice}`)}
        </MessageBar>
      ) : null}

      <fieldset className="flex min-w-0 flex-col lg:col-span-7">
        <legend className="px-1 text-subtitle text-neutral-fg1">
          {t("defaultLabel")}
        </legend>
        <p className="px-1 text-caption text-neutral-fg3">{t("defaultHint")}</p>
        <ul className="mt-3 flex flex-col gap-2">
          {defaultChoices.map((engine) => {
            const id = `${ids}-default-${engine.id}`;
            const detailsId = `${id}-details`;
            const selected = defaultEngine === engine.id;
            const open = expanded.has(engine.id);
            const line = hint(engine);
            return (
              <li
                key={engine.id}
                className={cn(
                  "rounded-lg border bg-card transition-colors duration-150 ease-jr motion-reduce:transition-none",
                  selected
                    ? "border-primary outline-2 -outline-offset-3 outline-primary"
                    : "border-neutral-stroke2",
                )}
              >
                <div className="flex items-start gap-1 p-1">
                  <label
                    htmlFor={id}
                    className={cn(
                      "flex min-h-14 min-w-0 flex-1 items-start gap-3 rounded-md p-2.5 text-body text-neutral-fg1",
                      disabled
                        ? "cursor-default"
                        : "cursor-pointer hover:bg-subtle-hover",
                    )}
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
                    <span className="flex min-w-0 flex-1 flex-col gap-1.5 sm:flex-row sm:items-start sm:gap-4">
                      <span className="flex min-w-0 flex-1 flex-col gap-0.5">
                        <span className="font-semibold">
                          {engineLabel(engine.id, engine.labelKey)}
                        </span>
                        {line ? (
                          <span className="text-caption text-neutral-fg3">
                            {line}
                          </span>
                        ) : null}
                      </span>
                      <span className="flex shrink-0 flex-wrap gap-1.5">
                        <span className={pill}>
                          {tAll(`images.speed.${engine.speedBadge}`)}
                        </span>
                        {engine.estimate ? (
                          <span className={pill}>
                            {t("costPill", {
                              credits: creditsText(engine.estimate.credits),
                            })}
                          </span>
                        ) : null}
                      </span>
                    </span>
                  </label>
                  <button
                    type="button"
                    aria-expanded={open}
                    aria-controls={detailsId}
                    onClick={() => toggleDetails(engine.id)}
                    className="flex size-11 shrink-0 items-center justify-center rounded-md text-neutral-fg2 outline-hidden focus-ring transition-colors duration-150 ease-jr hover:bg-subtle-hover hover:text-neutral-fg1 motion-reduce:transition-none"
                  >
                    <span className="sr-only">
                      {t("details", {
                        engine: engineLabel(engine.id, engine.labelKey),
                      })}
                    </span>
                    <ChevronDown
                      aria-hidden
                      strokeWidth={ICON_STROKE}
                      className={cn(
                        "size-5 transition-transform duration-150 ease-jr motion-reduce:transition-none",
                        open && "rotate-180",
                      )}
                    />
                  </button>
                </div>
                <div
                  id={detailsId}
                  hidden={!open}
                  className="flex flex-col gap-2 border-t border-neutral-stroke2 px-4 py-3 sm:pl-[3.25rem]"
                >
                  {engine.capabilityBadges.length > 0 ? (
                    <ul
                      aria-label={t("capabilities")}
                      className="flex flex-wrap gap-1.5"
                    >
                      {engine.capabilityBadges.map((badge) => (
                        <li
                          key={badge}
                          className={badgeVariants({
                            appearance: "outline",
                            color:
                              badge === "preview" || badge === "experimental"
                                ? "warning"
                                : "neutral",
                          })}
                        >
                          {badgeLabel(badge)}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                  <p className="text-caption text-neutral-fg3">
                    {availabilityText(engine)}
                  </p>
                </div>
              </li>
            );
          })}
        </ul>
      </fieldset>

      <div className="flex min-w-0 flex-col gap-6 lg:col-span-5">
        <section aria-labelledby={`${ids}-allowed`} className="flex flex-col">
          <h2
            id={`${ids}-allowed`}
            className="px-1 text-subtitle text-neutral-fg1"
          >
            {t("allowedLabel")}
          </h2>
          <p className="px-1 text-caption text-neutral-fg3">
            {t("allowedHint")}
          </p>
          <ul className="mt-3 flex flex-col divide-y divide-neutral-stroke2 rounded-lg border border-neutral-stroke2 bg-card">
            {catalog.items.map((engine) => {
              const nameId = `${ids}-allowed-${engine.id}`;
              const notesId = `${nameId}-notes`;
              const isDefault = engine.id === defaultEngine && defaultValid;
              return (
                <li
                  key={engine.id}
                  className="flex min-h-14 items-center gap-3 px-4 py-2"
                >
                  <span className="flex min-w-0 flex-1 flex-col">
                    <span className="flex flex-wrap items-center gap-2">
                      <span
                        id={nameId}
                        className="text-body font-semibold text-neutral-fg1"
                      >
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
                    <span
                      id={notesId}
                      className="text-caption text-neutral-fg3"
                    >
                      {availabilityText(engine)}
                    </span>
                  </span>
                  <Switch
                    className="min-h-11 shrink-0"
                    aria-labelledby={nameId}
                    aria-describedby={notesId}
                    checked={allowed.includes(engine.id)}
                    disabled={disabled}
                    onChange={(e) => toggleAllowed(engine.id, e.target.checked)}
                  />
                </li>
              );
            })}
          </ul>
        </section>

        {catalog.autoFallbackPlatform ? (
          <Card className="px-4 py-3">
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
      </div>

      {error ? (
        <MessageBar
          intent="error"
          layout="multiline"
          className="lg:col-span-12"
        >
          {localizeError(te, error)}
        </MessageBar>
      ) : null}
      {saved ? (
        <MessageBar intent="success" className="lg:col-span-12">
          {t("saved")}
        </MessageBar>
      ) : null}

      {!locked ? (
        <div className="sticky bottom-above-nav z-20 -mx-4 flex justify-end border-t border-neutral-stroke2 bg-card px-4 pt-4 pb-3 md:bottom-0 md:mx-0 md:rounded-lg md:border md:p-3 lg:col-span-12">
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
