"use client";

import { useTranslations } from "next-intl";

import { Repeat } from "lucide-react";

import { Tag } from "@/components/ui/tag";

/** "Putar ulang" label shown on every surface of a replay run (FR-068). */
export function ReplayBadge({ className }: { className?: string }) {
  const t = useTranslations("replays");
  return (
    <Tag variant="secondary" className={className}>
      <Repeat aria-hidden />
      {t("badge")}
    </Tag>
  );
}
