"use client";

import { useTranslations } from "next-intl";

import { CircleCheck } from "lucide-react";

import { StatePanel } from "@/components/public/state-page";

/** Final thank-you screen; also reached when a finished rater reopens the link. */
export function RateDone() {
  const t = useTranslations("rate.done");
  return (
    <StatePanel icon={CircleCheck} tone="teal" title={t("title")} className="py-8">
      <p>{t("body")}</p>
    </StatePanel>
  );
}
