import { getRequestConfig } from "next-intl/server";

import { isLocale } from "./locale";
import { resolveLocale } from "./resolve-locale";

export const TIME_ZONE = "Asia/Jakarta";

export default getRequestConfig(async ({ locale: explicit }) => {
  const locale = isLocale(explicit) ? explicit : await resolveLocale();
  return {
    locale,
    timeZone: TIME_ZONE,
    messages: (await import(`../../messages/${locale}.json`)).default,
  };
});
