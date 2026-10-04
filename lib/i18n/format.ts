import type { AppLocale } from "./locale";

const TIME_ZONE = "Asia/Jakarta";

const rupiahFormatter = new Intl.NumberFormat("id-ID", {
  style: "currency",
  currency: "IDR",
  maximumFractionDigits: 0,
  minimumFractionDigits: 0,
});

/** Indonesian Rupiah without a space, e.g. `Rp25.000` (FR-035), in every locale. */
export function formatRupiah(amount: number): string {
  return rupiahFormatter.format(amount).replace(/\s/g, "");
}

function intlLocale(locale: AppLocale): string {
  return locale === "id" ? "id-ID" : "en-US";
}

export function formatNumber(value: number, locale: AppLocale): string {
  return new Intl.NumberFormat(intlLocale(locale)).format(value);
}

export function formatDateTime(value: string | Date, locale: AppLocale): string {
  const date = typeof value === "string" ? new Date(value) : value;
  if (Number.isNaN(date.getTime())) return "";
  // Date and time are formatted apart and joined by hand: ICU builds disagree on
  // the combined pattern ("Oct 2, 2026, 8:40 AM" vs "Oct 2, 2026 at 8:40 AM"),
  // which broke hydration between the server runtime and the browser.
  const lang = intlLocale(locale);
  const day = new Intl.DateTimeFormat(lang, {
    dateStyle: "medium",
    timeZone: TIME_ZONE,
  }).format(date);
  const time = new Intl.DateTimeFormat(lang, {
    timeStyle: "short",
    timeZone: TIME_ZONE,
  }).format(date);
  return `${day}, ${time}`;
}

export function formatTime(value: string | Date, locale: AppLocale): string {
  const date = typeof value === "string" ? new Date(value) : value;
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat(intlLocale(locale), {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    timeZone: TIME_ZONE,
  }).format(date);
}

/** Date only (ISO date or date-time), e.g. `1 Des 2026`. */
export function formatDate(value: string | Date, locale: AppLocale): string {
  const date = typeof value === "string" ? new Date(value) : value;
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat(intlLocale(locale), {
    dateStyle: "medium",
    timeZone: TIME_ZONE,
  }).format(date);
}
