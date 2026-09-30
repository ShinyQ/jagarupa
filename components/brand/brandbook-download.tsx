"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";

import { Download } from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { getBrandbookLink } from "@/lib/actions/brand/versions.actions";
import { localizeError } from "@/lib/i18n/error-message";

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
    <Card className="p-4">
      <h2 className="text-subtitle font-semibold text-neutral-fg1">{t("brandbook")}</h2>
      <p className="mt-1 text-body text-neutral-fg2">{t("brandbookHint", { version })}</p>
      <div className="mt-3 flex flex-wrap gap-2">
        {(["id", "en"] as const).map((lang) => (
          <Button
            key={lang}
            type="button"
            variant="outline"
            size="lg"
            className="min-h-11"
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
        <MessageBar className="mt-3" intent="error" onDismiss={() => setError(null)}>
          {localizeError(te, error)}
        </MessageBar>
      ) : null}
    </Card>
  );
}
