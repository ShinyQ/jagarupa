import { getRequestConfig } from "next-intl/server";

import { DEFAULT_LOCALE, isLocale } from "./locale";
import { resolveLocale } from "./resolve-locale";

export const TIME_ZONE = "Asia/Jakarta";

type Messages = { [key: string]: string | Messages };

/** Fill keys missing in `primary` from `fallback` so users see English, never a raw key. */
function withFallback(primary: Messages, fallback: Messages): Messages {
  const merged: Messages = { ...fallback };
  for (const [key, value] of Object.entries(primary)) {
    const base = fallback[key];
    merged[key] =
      typeof value === "object" && typeof base === "object"
        ? withFallback(value, base)
        : value;
  }
  return merged;
}

export default getRequestConfig(async ({ locale: explicit }) => {
  const locale = isLocale(explicit) ? explicit : await resolveLocale();
  const messages = (await import(`../../messages/${locale}.json`))
    .default as Messages;
  const fallback =
    locale === DEFAULT_LOCALE
      ? messages
      : ((await import(`../../messages/${DEFAULT_LOCALE}.json`))
          .default as Messages);
  return {
    locale,
    timeZone: TIME_ZONE,
    messages: withFallback(messages, fallback),
  };
});
