"use client";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";

export default function SellerError({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  const t = useTranslations("common");
  return (
    <ErrorState
      title={t("error.title")}
      description={
        error.digest
          ? `${t("error.body")} ${t("error.reference", { id: error.digest })}`
          : t("error.body")
      }
      retry={
        <Button variant="primary" size="lg" onClick={reset}>
          {t("retry")}
        </Button>
      }
    />
  );
}
