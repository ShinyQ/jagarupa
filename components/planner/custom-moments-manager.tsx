"use client";

import { useState, useTransition } from "react";

import dynamic from "next/dynamic";

import { CalendarPlus, Pencil, Trash2 } from "lucide-react";

import { FieldShell } from "@/components/campaign/form-bits";
import { PageGrid, PageGridAside, PageGridMain } from "@/components/layout/page-grid";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { Input } from "@/components/ui/input";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { deleteCustomMoment } from "@/lib/actions/planner/delete-custom-moment";
import { saveCustomMoment } from "@/lib/actions/planner/save-custom-moment";
import { addDays, addMonths, formatMonthShort, formatPlanDate, monthOf, parseIsoDate } from "@/lib/planner/format";
import { type CustomMoment, PLANNER_LIMITS } from "@/lib/types/planner";

import { usePlannerText } from "./use-planner-text";

// Loaded on demand to keep the seller first-load JS budget (FR-032).
const ConfirmDialog = dynamic(() => import("./cancel-dialog").then((m) => m.ConfirmDialog));

type Draft = { id: string | null; name: string; date: string; endDate: string };

const EMPTY: Draft = { id: null, name: "", date: "", endDate: "" };

/** Custom moments CRUD, at most 10 (US7, T068): the list card, then the add or edit form in the rail. Demo sessions only read. */
export function CustomMomentsManager({
  initial,
  today,
  canEdit,
}: {
  initial: CustomMoment[];
  today: string;
  canEdit: boolean;
}) {
  const { t, locale, error: errorText } = usePlannerText();
  const [moments, setMoments] = useState(initial);
  const [draft, setDraft] = useState<Draft>(EMPTY);
  const [removing, setRemoving] = useState<CustomMoment | null>(null);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();
  const max = PLANNER_LIMITS.maxCustomMoments;
  const full = moments.length >= max && draft.id === null;
  const maxDate = `${addMonths(monthOf(today), PLANNER_LIMITS.viewMonthsAhead)}-28`;
  const endMax = draft.date ? addDays(draft.date, PLANNER_LIMITS.customRangeMaxDays - 1) : maxDate;
  const disabled = pending || !canEdit;

  function submit() {
    setError(null);
    startTransition(async () => {
      const result = await saveCustomMoment(
        { name: draft.name, date: draft.date, endDate: draft.endDate || null },
        draft.id,
      );
      if (!result.ok) {
        setError(result.error);
        return;
      }
      const saved = result.data;
      setMoments((current) =>
        draft.id
          ? current.map((m) => (m.customMomentId === draft.id ? saved : m))
          : [...current, saved].sort((a, b) => a.date.localeCompare(b.date)),
      );
      setDraft(EMPTY);
    });
  }

  function remove(moment: CustomMoment) {
    if (!moment.customMomentId) return;
    const id = moment.customMomentId;
    setError(null);
    startTransition(async () => {
      const result = await deleteCustomMoment(id);
      if (!result.ok) {
        setError(result.error);
        return;
      }
      setMoments((current) => current.filter((m) => m.customMomentId !== id));
    });
  }

  return (
    <PageGrid variant="8-4">
      <PageGridMain>
        <section aria-labelledby="custom-list" className="flex flex-col overflow-hidden rounded-lg border border-neutral-stroke2 bg-card">
          <div className="flex items-baseline justify-between gap-2 px-4 pt-4 pb-3">
            <h2 id="custom-list" className="text-subtitle font-semibold text-neutral-fg1">
              {t("custom.listTitle")}
            </h2>
            <span className="font-mono text-caption text-neutral-fg3 tabular-nums">
              {t("custom.count", { count: moments.length, max })}
            </span>
          </div>
          {moments.length === 0 ? (
            <EmptyState
              size="sm"
              icon={CalendarPlus}
              title={t("custom.empty")}
              description={t("custom.emptyBody")}
              className="border-t border-neutral-stroke2"
            />
          ) : (
            <ul className="border-t border-neutral-stroke2">
              {moments.map((moment) => (
                <li
                  key={moment.customMomentId ?? moment.name}
                  className="flex flex-wrap items-center gap-2 border-b border-neutral-stroke2 px-4 py-2 last:border-b-0"
                >
                  <span
                    aria-hidden
                    className="flex size-11 shrink-0 flex-col items-center justify-center rounded-md bg-brand-subtle text-brand-subtle-foreground"
                  >
                    <span className="font-display text-body leading-none font-extrabold metric">
                      {parseIsoDate(moment.date).getUTCDate()}
                    </span>
                    <span className="text-caption leading-tight font-semibold uppercase">
                      {formatMonthShort(moment.date, locale)}
                    </span>
                  </span>
                  <span className="flex min-w-0 flex-1 flex-col">
                    <span className="truncate text-body font-semibold text-neutral-fg1">{moment.name}</span>
                    <span className="text-caption text-neutral-fg3">
                      {moment.endDate && moment.endDate !== moment.date
                        ? `${formatPlanDate(moment.date, locale, "short")} ${t("common.until")} ${formatPlanDate(moment.endDate, locale)}`
                        : formatPlanDate(moment.date, locale)}
                    </span>
                  </span>
                  {moment.inUse ? (
                    <Badge appearance="tint" color="informative">
                      {t("custom.inUse")}
                    </Badge>
                  ) : null}
                  <Button
                    type="button"
                    variant="subtle"
                    className="min-h-11"
                    disabled={disabled}
                    aria-label={t("custom.editFor", { name: moment.name })}
                    onClick={() =>
                      setDraft({
                        id: moment.customMomentId ?? null,
                        name: moment.name,
                        date: moment.date,
                        endDate: moment.endDate ?? "",
                      })
                    }
                  >
                    <Pencil aria-hidden />
                    {t("custom.edit")}
                  </Button>
                  <Button
                    type="button"
                    variant="subtle"
                    className="min-h-11"
                    disabled={disabled || !!moment.inUse}
                    aria-label={t("custom.deleteFor", { name: moment.name })}
                    onClick={() => setRemoving(moment)}
                  >
                    <Trash2 aria-hidden />
                    {t("custom.delete")}
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </PageGridMain>

      <PageGridAside sticky>
        <form
          className="flex flex-col gap-3 rounded-lg border border-neutral-stroke2 bg-card p-4"
          onSubmit={(e) => {
            e.preventDefault();
            submit();
          }}
        >
          <h2 className="text-subtitle font-semibold text-neutral-fg1">
            {draft.id ? t("custom.editTitle") : t("custom.addTitle")}
          </h2>
          {full ? <MessageBar intent="warning">{t("custom.limit", { max })}</MessageBar> : null}
          <FieldShell
            htmlFor="custom-name"
            label={t("custom.name")}
            hint={t("custom.nameHint")}
            required
            counter={`${draft.name.length}/${PLANNER_LIMITS.customNameMaxLength}`}
          >
            <Input
              id="custom-name"
              className="min-h-11"
              value={draft.name}
              maxLength={PLANNER_LIMITS.customNameMaxLength}
              disabled={disabled || full}
              onChange={(e) => setDraft({ ...draft, name: e.target.value })}
            />
          </FieldShell>
          <div className="grid gap-3 sm:grid-cols-2">
            <FieldShell htmlFor="custom-date" label={t("custom.date")} required>
              <Input
                id="custom-date"
                type="date"
                className="min-h-11"
                value={draft.date}
                min={today}
                max={maxDate}
                disabled={disabled || full}
                onChange={(e) => setDraft({ ...draft, date: e.target.value })}
              />
            </FieldShell>
            <FieldShell htmlFor="custom-end" label={t("custom.endDate")} hint={t("custom.endDateHint", { days: PLANNER_LIMITS.customRangeMaxDays })}>
              <Input
                id="custom-end"
                type="date"
                className="min-h-11"
                value={draft.endDate}
                min={draft.date || today}
                max={endMax}
                disabled={disabled || full || !draft.date}
                onChange={(e) => setDraft({ ...draft, endDate: e.target.value })}
              />
            </FieldShell>
          </div>
          {error ? <MessageBar intent="error">{errorText(error)}</MessageBar> : null}
          <div className="flex flex-wrap gap-2">
            <Button
              type="submit"
              className="min-h-11"
              disabled={disabled || full || !draft.name.trim() || !draft.date}
            >
              {pending ? t("common.saving") : draft.id ? t("common.save") : t("custom.add")}
            </Button>
            {draft.id ? (
              <Button type="button" variant="outline" className="min-h-11" onClick={() => setDraft(EMPTY)} disabled={pending}>
                {t("common.cancel")}
              </Button>
            ) : null}
          </div>
        </form>
      </PageGridAside>

      {removing ? (
        <ConfirmDialog
          open
          onOpenChange={(open) => {
            if (!open) setRemoving(null);
          }}
          onConfirm={() => remove(removing)}
          title={t("custom.deleteTitle")}
          body={t("custom.deleteBody", { name: removing.name })}
          confirmLabel={t("custom.deleteConfirm")}
        />
      ) : null}
    </PageGrid>
  );
}
