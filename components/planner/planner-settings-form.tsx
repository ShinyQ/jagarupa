"use client";

import { type ReactNode, useState, useTransition } from "react";

import { PageGrid, PageGridMain } from "@/components/layout/page-grid";
import { Button } from "@/components/ui/button";
import { FilterSelect } from "@/components/ui/filter-dropdown";
import { MessageBar } from "@/components/ui/message-bar";
import { Switch } from "@/components/ui/switch";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { savePlannerSettings } from "@/lib/actions/planner/save-settings";
import {
  ID_PROVINCES,
  type PlannerSettings,
  type PlannerTimeZone,
  PLANNER_TIME_ZONES,
  TIME_ZONE_KEYS,
} from "@/lib/types/planner";

import { usePlannerText } from "./use-planner-text";

function SettingField({
  id,
  label,
  hint,
  children,
}: {
  id: string;
  label: string;
  hint: string;
  children: ReactNode;
}) {
  return (
    <div className="flex flex-col gap-2">
      <span className="text-body font-semibold text-neutral-fg1">
        {label}
      </span>
      {children}
      <p id={`${id}-hint`} className="text-caption text-neutral-fg3">
        {hint}
      </p>
    </div>
  );
}

function SettingsCard({ id, title, children }: { id: string; title: string; children: ReactNode }) {
  return (
    <section aria-labelledby={id} className="flex flex-col gap-4 rounded-lg border border-neutral-stroke2 bg-card p-4 md:p-5">
      <h2 id={id} className="text-subtitle font-semibold text-neutral-fg1">
        {title}
      </h2>
      {children}
    </section>
  );
}

/**
 * Time zone, province and moment reminders (US1, T034) as two cards with
 * FilterSelect pills. Read-only for demo sessions (the page header says so).
 */
export function PlannerSettingsForm({ initial, canEdit }: { initial: PlannerSettings; canEdit: boolean }) {
  const { t, error: errorText } = usePlannerText();
  const [timeZone, setTimeZone] = useState<PlannerTimeZone>(initial.timeZone);
  const [province, setProvince] = useState(initial.province ?? "");
  const [reminders, setReminders] = useState(initial.momentReminders);
  const [etag, setEtag] = useState(initial.etag ?? null);
  const [saved, setSaved] = useState(false);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();
  const disabled = pending || !canEdit;

  function save() {
    setError(null);
    setSaved(false);
    startTransition(async () => {
      const result = await savePlannerSettings(
        { timeZone, province: province || null, momentReminders: reminders },
        etag,
      );
      if (!result.ok) {
        setError(result.error);
        return;
      }
      setEtag(result.data.etag ?? null);
      setSaved(true);
    });
  }

  return (
    <PageGrid variant="8-4">
      <PageGridMain>
        <form
          className="flex flex-col gap-4"
          onSubmit={(e) => {
            e.preventDefault();
            save();
          }}
        >
          <SettingsCard id="planner-settings-region" title={t("settings.regionTitle")}>
            <div className="grid gap-4 sm:grid-cols-2">
              <SettingField id="planner-tz" label={t("settings.timeZone")} hint={t("settings.timeZoneHint")}>
                <FilterSelect
                  id="planner-tz"
                  label={t("settings.timeZone")}
                  value={timeZone}
                  disabled={disabled}
                  aria-describedby="planner-tz-hint"
                  onChange={(value) => setTimeZone(value as PlannerTimeZone)}
                  options={PLANNER_TIME_ZONES.map((zone) => ({
                    value: zone,
                    label: t(`settings.tz.${TIME_ZONE_KEYS[zone]}`),
                  }))}
                  className="self-start"
                />
              </SettingField>
              <SettingField id="planner-province" label={t("settings.province")} hint={t("settings.provinceHint")}>
                <FilterSelect
                  id="planner-province"
                  label={t("settings.province")}
                  value={province}
                  allValue=""
                  disabled={disabled}
                  aria-describedby="planner-province-hint"
                  onChange={setProvince}
                  options={[
                    { value: "", label: t("settings.provinceNone") },
                    ...ID_PROVINCES.map((code) => ({ value: code, label: t(`provinces.${code}`) })),
                  ]}
                  className="self-start"
                />
              </SettingField>
            </div>
          </SettingsCard>
          <SettingsCard id="planner-settings-reminders" title={t("settings.remindersTitle")}>
            <div className="flex flex-col gap-1">
              <Switch
                className="min-h-11"
                checked={reminders}
                disabled={disabled}
                label={t("settings.reminders")}
                onChange={(e) => setReminders(e.target.checked)}
              />
              <p className="text-caption text-neutral-fg3">{t("settings.remindersHint")}</p>
            </div>
          </SettingsCard>
          {error ? <MessageBar intent="error">{errorText(error)}</MessageBar> : null}
          {saved ? (
            <MessageBar intent="success" role="status">
              {t("settings.saved")}
            </MessageBar>
          ) : null}
          <Button type="submit" className="min-h-11 self-start" disabled={disabled}>
            {pending ? t("common.saving") : t("common.save")}
          </Button>
        </form>
      </PageGridMain>
    </PageGrid>
  );
}
