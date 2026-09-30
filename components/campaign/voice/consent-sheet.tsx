"use client";

import { useState } from "react";

import { useLocale, useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";

/**
 * Versioned voice consent (015 FR-038): shown before any microphone permission
 * request. Names the Speech location and the 24 hour draft retention.
 */
export function ConsentSheet({
  open,
  version,
  speechLocation,
  onAccept,
  onClose,
}: {
  open: boolean;
  version: string;
  speechLocation: string;
  onAccept: (language: "id" | "en") => Promise<boolean>;
  onClose: () => void;
}) {
  const t = useTranslations("voice.consent");
  const locale = useLocale();
  const [saving, setSaving] = useState(false);
  const points = ["purpose", "audio", "processing", "retention", "people", "withdraw"] as const;

  async function accept() {
    setSaving(true);
    const ok = await onAccept(locale === "en" ? "en" : "id");
    setSaving(false);
    if (ok) onClose();
  }

  return (
    <Dialog open={open} onOpenChange={(next) => !next && onClose()}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t("title")}</DialogTitle>
          <DialogDescription>{t("intro")}</DialogDescription>
        </DialogHeader>
        <ul className="flex list-disc flex-col gap-1.5 pl-5 text-body text-neutral-fg1">
          {points.map((key) => (
            <li key={key}>{t(`points.${key}`, { speechLocation })}</li>
          ))}
        </ul>
        <p className="font-mono text-caption text-neutral-fg3">{t("version", { version })}</p>
        <DialogFooter>
          <Button variant="outline" className="min-h-11" onClick={onClose}>
            {t("later")}
          </Button>
          <Button className="min-h-11" onClick={() => void accept()} disabled={saving}>
            {t("accept")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
