"use client";

import { useLocale } from "next-intl";

import { useCountUp } from "@/lib/hooks/use-count-up";

/** A whole number that counts up once on mount (SSR shows the final value). */
export function CountUpValue({ value, suffix = "" }: { value: number; suffix?: string }) {
  const locale = useLocale();
  const shown = useCountUp(value, { duration: 700 });
  return (
    <>
      {new Intl.NumberFormat(locale === "id" ? "id-ID" : "en-US").format(shown)}
      {suffix}
    </>
  );
}
