"use client";

import { useTranslations } from "next-intl";

import { AlertTriangle, Home, RotateCcw } from "lucide-react";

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
    <main className="flex min-h-dvh flex-col items-center justify-center bg-canvas px-4 py-10 text-neutral-fg1">
      <div
        role="alert"
        className="flex w-full max-w-[440px] flex-col items-center rounded-lg border border-neutral-stroke2 bg-neutral-bg1 px-6 py-11 text-center sm:px-11"
      >
        <AlertTriangle
          className="size-12 text-status-danger-fg"
          strokeWidth={1.25}
          aria-hidden
        />
        <h1 className="mt-4 text-title2 font-semibold">{t("title")}</h1>
        <p className="mt-2 max-w-sm text-body break-words text-neutral-fg2">
          {t("body")}
        </p>
        {error.digest ? (
          <p className="mt-2 font-mono text-caption break-all text-neutral-fg3">
            {t("reference", { id: error.digest })}
          </p>
        ) : null}
        <div className="mt-6 flex flex-wrap items-center justify-center gap-2">
          <Button variant="primary" size="lg" onClick={reset}>
            <RotateCcw aria-hidden />
            {tc("retry")}
          </Button>
          <Button asChild variant="outline" size="lg">
            <a href="/app">
              <Home aria-hidden />
              {t("home")}
            </a>
          </Button>
        </div>
      </div>
    </main>
  );
}
