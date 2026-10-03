"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { BadgeCheck, History, Pencil, RefreshCw } from "lucide-react";

import { Button, buttonVariants } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { createKitDraft } from "@/lib/actions/brand/draft.actions";
import { localizeError } from "@/lib/i18n/error-message";
import { cn } from "@/lib/utils";

/** "Ubah" (draft from the active version), "Buat ulang", history and regulated links (T043). */
export function KitActions({ hasDraft }: { hasDraft: boolean }) {
  const t = useTranslations("brand.page");
  const te = useTranslations("errors");
  const router = useRouter();
  const [pending, setPending] = useState(false);
  const [error, setError] = useState<ActionErrorPayload | null>(null);

  async function edit() {
    if (hasDraft) {
      router.push("/app/brand/review");
      return;
    }
    setPending(true);
    setError(null);
    const result = await createKitDraft();
    if (result.ok || result.error.code === "BRANDKIT_DRAFT_EXISTS") {
      router.push("/app/brand/review");
      return;
    }
    setPending(false);
    setError(result.error);
  }

  const linkClass = cn(
    buttonVariants({ variant: "secondary" }),
    "min-h-11 w-full justify-center sm:w-auto",
  );

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-col gap-2 sm:flex-row sm:flex-wrap sm:items-center">
        <Button
          type="button"
          variant="primary"
          size="lg"
          className="w-full sm:w-auto"
          disabled={pending}
          onClick={edit}
        >
          <Pencil aria-hidden />
          {pending ? t("editing") : t("edit")}
        </Button>
        <div className="grid grid-cols-1 gap-2 sm:flex sm:flex-wrap">
          <Link href="/app/brand/setup" className={linkClass}>
            <RefreshCw aria-hidden />
            {t("regenerate")}
          </Link>
          <Link href="/app/brand/history" className={linkClass}>
            <History aria-hidden />
            {t("history")}
          </Link>
          <Link href="/app/brand/regulated" className={linkClass}>
            <BadgeCheck aria-hidden />
            {t("regulated")}
          </Link>
        </div>
      </div>
      {error ? (
        <MessageBar intent="error" onDismiss={() => setError(null)}>
          {localizeError(te, error)}
        </MessageBar>
      ) : null}
    </div>
  );
}
