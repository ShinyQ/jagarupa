"use client";

import { useTranslations } from "next-intl";

import { AlertTriangle, Home, RotateCcw } from "lucide-react";

import { StatePage, StatePanel } from "@/components/public/state-page";
import { Button } from "@/components/ui/button";

export default function RootError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const t = useTranslations("common.error");
  const tc = useTranslations("common");
  return (
    <StatePage>
      <StatePanel
        role="alert"
        icon={AlertTriangle}
        tone="danger"
        title={t("title")}
        actions={
          <>
            <Button
              variant="primary"
              size="lg"
              className="w-full sm:w-auto"
              onClick={reset}
            >
              <RotateCcw aria-hidden />
              {tc("retry")}
            </Button>
            <Button
              asChild
              variant="outline"
              size="lg"
              className="w-full sm:w-auto"
            >
              <a href="/app">
                <Home aria-hidden />
                {t("home")}
              </a>
            </Button>
          </>
        }
      >
        <p>{t("body")}</p>
        {error.digest ? (
          <p className="font-mono text-caption break-all text-neutral-fg3">
            {t("reference", { id: error.digest })}
          </p>
        ) : null}
      </StatePanel>
    </StatePage>
  );
}
