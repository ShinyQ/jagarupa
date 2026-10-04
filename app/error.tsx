"use client";

import { useTranslations } from "next-intl";

import { Home, RotateCcw } from "lucide-react";

import { StateSplit } from "@/components/public/state-page";
import { Button } from "@/components/ui/button";

export default function RootError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const t = useTranslations("common");
  return (
    <StateSplit
      role="alert"
      message={t("error.panel")}
      tileTag={t("exampleTag")}
      title={t("error.title")}
      actions={
        <>
          <Button variant="primary" size="lg" className="w-full" onClick={reset}>
            <RotateCcw aria-hidden />
            {t("retry")}
          </Button>
          <Button asChild variant="outline" size="lg" className="w-full">
            <a href="/app">
              <Home aria-hidden />
              {t("error.home")}
            </a>
          </Button>
        </>
      }
    >
      <p>{t("error.body")}</p>
      {error.digest ? (
        <p className="font-mono text-caption break-all text-neutral-fg3">
          {t("error.reference", { id: error.digest })}
        </p>
      ) : null}
    </StateSplit>
  );
}
