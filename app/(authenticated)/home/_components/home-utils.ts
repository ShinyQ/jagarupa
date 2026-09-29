import type { ConversationLog } from "@/lib/actions/logs/logs.actions";

export type DailyPoint = {
  key: string;
  label: string;
  conversations: number;
  errors: number;
  cost: number;
  tokens: number;
};

export function greeting(hour: number) {
  if (hour < 12) return "Good morning";
  if (hour < 18) return "Good afternoon";
  return "Good evening";
}

/** First name for the greeting, from a display name or an email local part. */
export function friendlyName(name?: string) {
  const raw = name?.trim().split(/\s+/)[0] ?? "";
  const local = raw.includes("@") ? raw.split("@")[0].split(/[._-]/)[0] : raw;
  return local ? local.charAt(0).toUpperCase() + local.slice(1) : "there";
}

export function timeAgo(iso: string) {
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return iso;
  const diff = Math.max(0, Date.now() - then);
  const mins = Math.floor(diff / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

export function compactNumber(n: number) {
  return new Intl.NumberFormat(undefined, {
    notation: n >= 10_000 ? "compact" : "standard",
    maximumFractionDigits: 1,
  }).format(n);
}

/** Bucket recent logs into per-day totals for the last `days` days. */
export function buildDailySeries(
  logs: ConversationLog[],
  days = 14,
): DailyPoint[] {
  const out: DailyPoint[] = [];
  const index = new Map<string, DailyPoint>();
  const today = new Date();
  today.setHours(0, 0, 0, 0);
  for (let i = days - 1; i >= 0; i--) {
    const d = new Date(today);
    d.setDate(today.getDate() - i);
    const key = d.toISOString().slice(0, 10);
    const point: DailyPoint = {
      key,
      label: d.toLocaleDateString(undefined, {
        month: "short",
        day: "numeric",
      }),
      conversations: 0,
      errors: 0,
      cost: 0,
      tokens: 0,
    };
    index.set(key, point);
    out.push(point);
  }
  for (const log of logs) {
    const t = new Date(log.timestamp);
    if (Number.isNaN(t.getTime())) continue;
    const point = index.get(t.toISOString().slice(0, 10));
    if (!point) continue;
    point.conversations += 1;
    point.cost += log.cost;
    point.tokens += log.inputTokens + log.outputTokens;
    if (log.status === "error" || log.status === "timeout") point.errors += 1;
  }
  return out;
}

/**
 * Week-over-week change of conversations in the series. Returns undefined when
 * the sample may be truncated or the prior week has no data to compare with.
 */
export function weekOverWeek(series: DailyPoint[], complete: boolean) {
  if (!complete || series.length < 14) return undefined;
  const sum = (arr: DailyPoint[]) =>
    arr.reduce((acc, p) => acc + p.conversations, 0);
  const current = sum(series.slice(-7));
  const prior = sum(series.slice(-14, -7));
  if (prior === 0) return undefined;
  const pct = ((current - prior) / prior) * 100;
  const sign = pct > 0 ? "+" : pct < 0 ? "-" : "";
  return `${sign}${Math.abs(pct).toFixed(1)}%`;
}
