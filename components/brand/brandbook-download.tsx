"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";

import { BookOpen, Download } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { getBrandbookLink } from "@/lib/actions/brand/versions.actions";
import { localizeError } from "@/lib/i18n/error-message";
import { ICON_STROKE } from "@/components/ui/icon-stroke";

/** Brand book per version in Bahasa or English, through a short-lived link (FR-046, FR-047). */
export function BrandbookDownload({ version }: { version: number }) {
  const t = useTranslations("brand.page");
  const te = useTranslations("errors");
  const [pending, setPending] = useState<"id" | "en" | null>(null);
  const [error, setError] = useState<ActionErrorPayload | null>(null);

  async function download(lang: "id" | "en") {
    setPending(lang);
    setError(null);
    const result = await getBrandbookLink(version, lang);
    setPending(null);
    if (result.ok) {
      window.location.assign(result.data.url);
    } else {
      setError(result.error);
    }
  }

  return (
    <Card className="flex flex-col gap-4 p-4 md:flex-row md:flex-wrap md:items-center md:justify-between md:p-5">
      <div className="flex min-w-0 items-start gap-3">
        <span
          aria-hidden
          className="flex size-11 shrink-0 items-center justify-center rounded-md bg-brand-subtle text-brand-subtle-foreground"
        >
          <BookOpen strokeWidth={ICON_STROKE} className="size-5" />
        </span>
        <div className="min-w-0">
          <h2 className="text-title3 text-neutral-fg1">{t("brandbook")}</h2>
          <p className="mt-0.5 text-body text-neutral-fg2">{t("brandbookHint", { version })}</p>
        </div>
      </div>
      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap md:shrink-0">
        {(["id", "en"] as const).map((lang) => (
          <Button
            key={lang}
            type="button"
            variant="outline"
            className="w-full sm:w-auto"
            disabled={pending !== null}
            onClick={() => download(lang)}
          >
            <Download aria-hidden />
            {pending === lang
              ? t("brandbookLoading")
              : lang === "id"
                ? t("brandbookId")
                : t("brandbookEn")}
          </Button>
        ))}
      </div>
      {error ? (
        <MessageBar className="md:basis-full" intent="error" onDismiss={() => setError(null)}>
          {localizeError(te, error)}
        </MessageBar>
      ) : null}
    </Card>
  );
}
