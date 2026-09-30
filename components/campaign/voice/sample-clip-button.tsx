"use client";

import { useTranslations } from "next-intl";

import { Play } from "lucide-react";

import { Button } from "@/components/ui/button";

/** Demo sessions only: sends the bundled fictional sample through the same pipeline (FR-048). */
export function SampleClipButton({ disabled, onPlay }: { disabled?: boolean; onPlay: () => void }) {
  const t = useTranslations("voice.sample");
  return (
    <Button variant="outline" className="min-h-11" disabled={disabled} onClick={onPlay}>
      <Play aria-hidden />
      {t("play")}
    </Button>
  );
}
