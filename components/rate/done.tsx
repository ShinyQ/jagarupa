"use client";

import { useTranslations } from "next-intl";

import { CircleCheck } from "lucide-react";

/** Final thank-you screen; also reached when a finished rater reopens the link. */
export function RateDone() {
  const t = useTranslations("rate.done");
  return (
    <div className="flex flex-col items-center gap-3 py-8 text-center">
      <CircleCheck aria-hidden className="size-12 text-status-success-fg" strokeWidth={1.5} />
      <h1 className="text-title2 font-semibold text-neutral-fg1">{t("title")}</h1>
      <p className="text-body text-neutral-fg2">{t("body")}</p>
    </div>
  );
}
