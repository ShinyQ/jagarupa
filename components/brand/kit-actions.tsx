"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";

import { MoreHorizontal, Pencil } from "lucide-react";

import { Button } from "@/components/ui/button";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { createKitDraft } from "@/lib/actions/brand/draft.actions";
import { localizeError } from "@/lib/i18n/error-message";

const KitOverflowMenu = dynamic(() => import("./kit-overflow-menu"), {
  ssr: false,
  loading: () => (
    <Button type="button" variant="secondary" size="icon" disabled aria-hidden tabIndex={-1}>
      <MoreHorizontal aria-hidden strokeWidth={ICON_STROKE} />
    </Button>
  ),
});

/**
 * "Edit" (a draft from the active version) as the one primary action (T043).
 * Below the desktop width the secondary links sit in a "more" menu; on
 * desktop the page renders them as subtle buttons.
 */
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

  return (
    <div className="flex min-w-0 flex-1 flex-col gap-2 sm:flex-none">
      <div className="flex items-center gap-2">
        <Button
          type="button"
          variant="primary"
          className="flex-1 sm:flex-none"
          disabled={pending}
          onClick={edit}
        >
          <Pencil aria-hidden />
          {pending ? t("editing") : t("edit")}
        </Button>
        <div className="xl:hidden">
          <KitOverflowMenu
            labels={{
              more: t("more"),
              regenerate: t("regenerate"),
              history: t("history"),
              regulated: t("regulated"),
            }}
          />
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
