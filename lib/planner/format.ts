import { formatRupiah } from "@/lib/i18n/format";
import type { AppLocale } from "@/lib/i18n/locale";
import {
  ATTENTION_CODES,
  NOTICE_CODES,
  type Occurrence,
  type PlanItem,
  type PlanItemState,
  type PlannerTimeZone,
  type PlanPeriod,
  type PlanState,
  PLANNER_LIMITS,
} from "@/lib/types/planner";

export { formatRupiah };

const DEFAULT_TIME_ZONE: PlannerTimeZone = "Asia/Jakarta";

function intlLocale(locale: AppLocale): string {
  return locale === "id" ? "id-ID" : "en-US";
}

/** `YYYY-MM-DD` as a UTC midnight date, so calendar dates never shift by time zone. */
export function parseIsoDate(value: string): Date {
  const [y, m, d] = value.slice(0, 10).split("-").map(Number);
  return new Date(Date.UTC(y, (m ?? 1) - 1, d ?? 1));
}

export function toIsoDate(date: Date): string {
  return date.toISOString().slice(0, 10);
}

export function addDays(value: string, days: number): string {
  const date = parseIsoDate(value);
  date.setUTCDate(date.getUTCDate() + days);
  return toIsoDate(date);
}

export function daysBetween(from: string, to: string): number {
  return Math.round((parseIsoDate(to).getTime() - parseIsoDate(from).getTime()) / 86_400_000);
}

/** Calendar date (`YYYY-MM-DD`) such as `11 Nov 2026`, independent of the viewer's zone. */
export function formatPlanDate(
  value: string | null | undefined,
  locale: AppLocale,
  style: "medium" | "short" | "long" = "medium",
): string {
  if (!value) return "";
  const date = parseIsoDate(value);
  if (Number.isNaN(date.getTime())) return "";
  const options: Intl.DateTimeFormatOptions =
    style === "short"
      ? { day: "numeric", month: "short", timeZone: "UTC" }
      : style === "long"
        ? { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }
        : { dateStyle: "medium", timeZone: "UTC" };
  return new Intl.DateTimeFormat(intlLocale(locale), options).format(date);
}

/** Timestamp in the plan time zone, e.g. `11 Nov 2026 09.00`. */
export function formatPlanDateTime(
  value: string | null | undefined,
  locale: AppLocale,
  timeZone: PlannerTimeZone = DEFAULT_TIME_ZONE,
): string {
  if (!value) return "";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat(intlLocale(locale), {
    dateStyle: "medium",
    timeStyle: "short",
    timeZone,
  }).format(date);
}

/** `2026-11` as `November 2026`. */
export function formatMonth(month: string, locale: AppLocale): string {
  return new Intl.DateTimeFormat(intlLocale(locale), {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  }).format(parseIsoDate(`${month}-01`));
}

/** Short month of a date, e.g. `Nov`. */
export function formatMonthShort(value: string, locale: AppLocale): string {
  return new Intl.DateTimeFormat(intlLocale(locale), { month: "short", timeZone: "UTC" }).format(
    parseIsoDate(value),
  );
}

/** Monday-first short weekday names for the month grid header. */
export function weekdayNames(locale: AppLocale): string[] {
  const format = new Intl.DateTimeFormat(intlLocale(locale), { weekday: "short", timeZone: "UTC" });
  // 2024-01-01 is a Monday.
  return Array.from({ length: 7 }, (_, i) => format.format(new Date(Date.UTC(2024, 0, 1 + i))));
}

export function formatCount(value: number, locale: AppLocale): string {
  return new Intl.NumberFormat(intlLocale(locale)).format(value);
}

/** Today (`YYYY-MM-DD`) in the plan time zone. */
export function todayInZone(
  timeZone: PlannerTimeZone = DEFAULT_TIME_ZONE,
  now: Date = new Date(),
): string {
  return new Intl.DateTimeFormat("en-CA", {
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    timeZone,
  }).format(now);
}

export function monthOf(date: string): string {
  return date.slice(0, 7);
}

export function addMonths(month: string, count: number): string {
  const [y, m] = month.split("-").map(Number);
  const index = y * 12 + (m - 1) + count;
  const year = Math.floor(index / 12);
  return `${String(year).padStart(4, "0")}-${String((index % 12) + 1).padStart(2, "0")}`;
}

export function monthsBetween(from: string, to: string): number {
  const [fy, fm] = from.split("-").map(Number);
  const [ty, tm] = to.split("-").map(Number);
  return (ty - fy) * 12 + (tm - fm);
}

/** Month grid cells (Monday first), padded with the days of the nearby months to full weeks. */
export function monthGridDays(month: string): { date: string; inMonth: boolean }[] {
  const firstDay = `${month}-01`;
  const lead = (parseIsoDate(firstDay).getUTCDay() + 6) % 7;
  const length = daysBetween(firstDay, `${addMonths(month, 1)}-01`);
  const cells = Math.ceil((lead + length) / 7) * 7;
  const start = addDays(firstDay, -lead);
  return Array.from({ length: cells }, (_, i) => {
    const date = addDays(start, i);
    return { date, inMonth: monthOf(date) === month };
  });
}

/** Monday of the ISO week of a date. */
export function weekStart(date: string): string {
  const day = (parseIsoDate(date).getUTCDay() + 6) % 7;
  return addDays(date, -day);
}

/** Display name: custom moments show their own name, calendar moments their message key. */
export function occurrenceName(
  t: { (key: string): string; has: (key: string) => boolean },
  occurrence: Pick<Occurrence, "nameKey" | "customName">,
): string {
  if (occurrence.customName) return occurrence.customName;
  return t.has(occurrence.nameKey) ? t(occurrence.nameKey) : t("moments.custom.name");
}

export type Plannability = "ok" | "unset" | "past" | "beyond";

/**
 * Whether a moment can join a plan (FR-008): its date is known, not before
 * today, and inside the plan horizon (the current month plus the next
 * `maxMonths - 1`). Moments whose latest start passed stay plannable while the
 * moment is still today or ahead; they are made as soon as possible.
 */
export function plannability(occurrence: Occurrence, today: string): Plannability {
  if (occurrence.dateStatus === "unset" || !occurrence.date) return "unset";
  if ((occurrence.endDate ?? occurrence.date) < today) return "past";
  if (monthsBetween(monthOf(today), monthOf(occurrence.date)) >= PLANNER_LIMITS.maxMonths) {
    return "beyond";
  }
  return "ok";
}

export function isPlannable(occurrence: Occurrence, today: string): boolean {
  return plannability(occurrence, today) === "ok";
}

/** First month that is out of the plan horizon (for the "beyond" hint). */
export function horizonEnd(today: string): string {
  return addMonths(monthOf(today), PLANNER_LIMITS.maxMonths - 1);
}

/** The latest start already passed: the item will be made as soon as possible. */
export function isLateOccurrence(occurrence: Occurrence, today: string): boolean {
  return !!occurrence.latestStart && occurrence.latestStart < today;
}

/** An unstarted item that may be late: its moment is less than 2 days away or it has no slack. */
export function isLateItem(item: PlanItem, today: string): boolean {
  if (!["draft", "scheduled", "waiting_credits", "needs_attention", "missed"].includes(item.state)) {
    return false;
  }
  return daysBetween(today, item.occurrenceDate) < 2 || item.window.start === item.window.latestStart;
}

/**
 * Plan period covering the selected dates, or null when it breaks the horizon:
 * months_between(current, startMonth) + months must stay within `maxMonths`.
 */
export function periodFor(dates: string[], currentMonth?: string): PlanPeriod | null {
  if (dates.length === 0) return null;
  const months = dates.map(monthOf).sort();
  const first = months[0];
  const span = monthsBetween(first, months[months.length - 1]) + 1;
  if (span > PLANNER_LIMITS.maxMonths) return null;
  if (currentMonth) {
    const ahead = monthsBetween(currentMonth, first);
    if (ahead < 0 || ahead + span > PLANNER_LIMITS.maxMonths) return null;
  }
  return { startMonth: first, months: span };
}

/**
 * True when a draft item keeps the plan from being confirmed (FR-016, FR-017):
 * a G1 or rules block, a BLOCKER finding, an unconfirmed MAJOR finding, or an
 * estimate that could not be computed.
 */
export function blocksConfirm(
  item: PlanItem,
  estimate?: { unavailableReason?: string | null } | null,
): boolean {
  if (item.state !== "draft") return false;
  const code = item.attention?.code;
  if (code === "G1_BLOCKED" || code === "RULES_BLOCKER" || code === "RULES_MAJOR_UNCONFIRMED") return true;
  if (estimate?.unavailableReason) return true;
  const confirmed = new Set(item.confirmedMajorRuleIds ?? []);
  return (item.findings ?? []).some(
    (f) => f.severity === "BLOCKER" || (f.severity === "MAJOR" && !confirmed.has(f.ruleId)),
  );
}

/** Occurrence date of an occurrence id (`moment:YYYY-MM-DD`). */
export function occurrenceIdDate(occurrenceId: string): string | null {
  const day = occurrenceId.split(":")[1];
  return day && /^\d{4}-\d{2}-\d{2}$/.test(day) ? day : null;
}

export function planStateKey(state: PlanState): `planState.${PlanState}` {
  return `planState.${state}`;
}

export function itemStateKey(state: PlanItemState): `state.${PlanItemState}` {
  return `state.${state}`;
}

export type StateTone = "brand" | "success" | "warning" | "danger" | "neutral" | "informative";

const ITEM_STATE_TONE: Record<PlanItemState, StateTone> = {
  draft: "neutral",
  scheduled: "informative",
  waiting_credits: "warning",
  queued: "informative",
  running: "brand",
  ready: "success",
  approved: "success",
  changes_requested: "warning",
  needs_attention: "danger",
  missed: "danger",
  cancelled: "neutral",
};

const PLAN_STATE_TONE: Record<PlanState, StateTone> = {
  draft: "neutral",
  active: "brand",
  completed: "success",
  cancelled: "neutral",
};

export function itemStateTone(state: PlanItemState): StateTone {
  return ITEM_STATE_TONE[state] ?? "neutral";
}

export function planStateTone(state: PlanState): StateTone {
  return PLAN_STATE_TONE[state] ?? "neutral";
}

/** `attention.<CODE>` for known codes, `attention.generic` otherwise. */
export function attentionKey(code: string | null | undefined): string {
  return code && (ATTENTION_CODES as readonly string[]).includes(code)
    ? `attention.${code}`
    : "attention.generic";
}

export function noticeKey(code: string): string {
  return (NOTICE_CODES as readonly string[]).includes(code) ? `notices.${code}` : "notices.generic";
}

/**
 * Dispatch order the api follows (earliest window start, then the moment date,
 * then item id): used to list items and to find the next one to review.
 */
export function dispatchOrder(items: readonly PlanItem[]): PlanItem[] {
  return [...items].sort(
    (a, b) =>
      a.window.start.localeCompare(b.window.start) ||
      a.occurrenceDate.localeCompare(b.occurrenceDate) ||
      a.itemId.localeCompare(b.itemId),
  );
}

export type ItemGroup = { occurrenceId: string; date: string; items: PlanItem[] };

/** Items grouped by moment occurrence, groups ordered by date. */
export function groupByOccurrence(items: readonly PlanItem[]): ItemGroup[] {
  const groups = new Map<string, ItemGroup>();
  for (const item of dispatchOrder(items)) {
    const group = groups.get(item.occurrenceId);
    if (group) group.items.push(item);
    else {
      groups.set(item.occurrenceId, {
        occurrenceId: item.occurrenceId,
        date: item.occurrenceDate,
        items: [item],
      });
    }
  }
  return [...groups.values()].sort(
    (a, b) => a.date.localeCompare(b.date) || a.occurrenceId.localeCompare(b.occurrenceId),
  );
}

/** Items ready for review ("Siap dicek") in dispatch order, with a run to open. */
export function reviewQueue(items: readonly PlanItem[]): PlanItem[] {
  return dispatchOrder(items).filter((item) => item.state === "ready" && !!item.latestRunId);
}

const LIVE_STATES: readonly PlanItemState[] = ["scheduled", "waiting_credits", "queued", "running"];

/** True while the dispatcher may still change the plan (15 s refresh). */
export function isPlanLive(items: readonly PlanItem[]): boolean {
  return items.some((item) => LIVE_STATES.includes(item.state));
}
