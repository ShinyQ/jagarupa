"use client";

import { useRouter } from "next/navigation";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { localizeError } from "@/lib/i18n/error-message";

/** Localized action error; stale writes (FR-039) get a reload action. */
export function ActionErrorBar({
  error,
  className,
}: {
  error: ActionErrorPayload;
  className?: string;
}) {
  const te = useTranslations("errors");
  const t = useTranslations("library.detail");
  const router = useRouter();
  return (
    <MessageBar
      intent="error"
      layout="multiline"
      className={className}
      actions={
        error.code === "LIBRARY_CONFLICT" ? (
          <Button
            type="button"
            variant="outline"
            className="min-h-11"
            onClick={() => router.refresh()}
          >
            {t("reload")}
          </Button>
        ) : undefined
      }
    >
      {localizeError(te, error)}
    </MessageBar>
  );
}
