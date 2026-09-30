"use client";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";

/** "Lanjutkan brief suara tadi?" after a reload within 24 hours (US5 scenario 8). */
export function ResumeBanner({ onResume, onDiscard }: { onResume: () => void; onDiscard: () => void }) {
  const t = useTranslations("voice.resume");
  return (
    <MessageBar
      intent="info"
      actions={
        <>
          <Button size="sm" variant="outline" onClick={onResume}>
            {t("resume")}
          </Button>
          <Button size="sm" variant="subtle" onClick={onDiscard}>
            {t("discard")}
          </Button>
        </>
      }
    >
      {t("body")}
    </MessageBar>
  );
}
