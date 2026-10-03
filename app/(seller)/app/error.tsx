"use client";

import { useTranslations } from "next-intl";

import { AlertTriangle, RotateCcw } from "lucide-react";

import { StatePanel } from "@/components/public/state-page";
import { Button } from "@/components/ui/button";

export default function SellerError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const t = useTranslations("common");
  return (
    <StatePanel
      role="alert"
      icon={AlertTriangle}
      tone="danger"
      title={t("error.title")}
      className="px-4 py-16"
      actions={
        <Button
          variant="primary"
          size="lg"
          className="w-full sm:w-auto"
          onClick={reset}
        >
          <RotateCcw aria-hidden />
          {t("retry")}
        </Button>
      }
    >
      <p>{t("error.body")}</p>
      {error.digest ? (
        <p className="font-mono text-caption break-all text-neutral-fg3">
          {t("error.reference", { id: error.digest })}
        </p>
      ) : null}
    </StatePanel>
  );
}
