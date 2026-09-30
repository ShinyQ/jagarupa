"use client";

import { useState, useTransition } from "react";

import { FieldShell } from "@/components/campaign/form-bits";
import { Button } from "@/components/ui/button";
import { inputClassName } from "@/components/ui/input";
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
import { cn } from "@/lib/utils";

import { usePlannerText } from "./use-planner-text";

/** Time zone, province and moment reminders (US1, T034). Read-only for demo sessions. */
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
  const selectClass = cn(inputClassName, "min-h-11 appearance-auto");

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
    <form
      className="flex flex-col gap-4 rounded-lg border border-neutral-stroke2 bg-card p-4"
      onSubmit={(e) => {
        e.preventDefault();
        save();
      }}
    >
      {!canEdit ? <MessageBar intent="info">{t("settings.demoNote")}</MessageBar> : null}
      <FieldShell htmlFor="planner-tz" label={t("settings.timeZone")} hint={t("settings.timeZoneHint")} required>
        <select
          id="planner-tz"
          className={selectClass}
          value={timeZone}
          disabled={disabled}
          onChange={(e) => setTimeZone(e.target.value as PlannerTimeZone)}
        >
          {PLANNER_TIME_ZONES.map((zone) => (
            <option key={zone} value={zone}>
              {t(`settings.tz.${TIME_ZONE_KEYS[zone]}`)}
            </option>
          ))}
        </select>
      </FieldShell>
      <FieldShell htmlFor="planner-province" label={t("settings.province")} hint={t("settings.provinceHint")}>
        <select
          id="planner-province"
          className={selectClass}
          value={province}
          disabled={disabled}
          onChange={(e) => setProvince(e.target.value)}
        >
          <option value="">{t("settings.provinceNone")}</option>
          {ID_PROVINCES.map((code) => (
            <option key={code} value={code}>
              {t(`provinces.${code}`)}
            </option>
          ))}
        </select>
      </FieldShell>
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
  );
}
