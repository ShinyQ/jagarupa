"use client";

import { useEffect, useState } from "react";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";

type Browser = "android" | "ios" | "desktop";

function detectBrowser(): Browser {
  const ua = navigator.userAgent;
  if (/iPhone|iPad|iPod/i.test(ua)) return "ios";
  if (/Android/i.test(ua)) return "android";
  return "desktop";
}

/** Microphone permission denied: short steps for the seller's browser (FR-005, US5). */
export function PermissionHelp({ onRetry, onType }: { onRetry: () => void; onType: () => void }) {
  const t = useTranslations("voice.permission");
  const [browser, setBrowser] = useState<Browser>("android");
  useEffect(() => setBrowser(detectBrowser()), []);
  const steps = ["1", "2", "3"].map((n) => t(`steps.${browser}.${n}`));
  return (
    <MessageBar
      intent="warning"
      layout="multiline"
      title={t("title")}
      actions={
        <>
          <Button size="sm" variant="outline" onClick={onRetry}>
            {t("retry")}
          </Button>
          <Button size="sm" variant="outline" onClick={onType}>
            {t("type")}
          </Button>
        </>
      }
    >
      <ol className="mt-1 list-decimal pl-5">
        {steps.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ol>
    </MessageBar>
  );
}
