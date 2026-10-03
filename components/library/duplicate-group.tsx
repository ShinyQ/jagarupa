"use client";

import { useState, useTransition } from "react";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { Copy } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { ICON_STROKE } from "@/components/ui/icon-stroke";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { overrideLibraryDuplicate } from "@/lib/actions/library/assets.actions";
import type {
  AssetDuplicate,
  DuplicateGroup as DuplicateGroupResult,
  DuplicateOverrideAction,
} from "@/lib/actions/library/library.types";

import { ActionErrorBar } from "./action-error-bar";

/** Duplicate group of one asset with make-primary and "Bukan duplikat" (FR-035, US3-5). */
export function DuplicateGroup({
  assetId,
  duplicate,
  canEdit,
}: {
  assetId: string;
  duplicate: AssetDuplicate;
  canEdit: boolean;
}) {
  const t = useTranslations("library.duplicates");
  const router = useRouter();
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [group, setGroup] = useState<DuplicateGroupResult | null>(null);
  const [pending, startTransition] = useTransition();

  if (!duplicate.groupId) return null;
  const hidden = !duplicate.isPrimary;

  function run(action: DuplicateOverrideAction) {
    setError(null);
    startTransition(async () => {
      const result = await overrideLibraryDuplicate(assetId, action);
      if (!result.ok) {
        setError(result.error);
        return;
      }
      setGroup(result.data);
      router.refresh();
    });
  }

  const others = group
    ? group.memberIds.filter((id) => id !== assetId).length
    : null;

  return (
    <div className="flex flex-col gap-3">
      <p className="flex items-start gap-2 text-body text-neutral-fg1">
        <Copy
          aria-hidden
          strokeWidth={ICON_STROKE}
          className="mt-0.5 size-4 shrink-0 text-neutral-fg2"
        />
        {hidden ? t("isHidden") : t("isPrimary")}
      </p>
      <p className="text-caption text-neutral-fg3">{t("body")}</p>
      {hidden && duplicate.primaryId ? (
        <Link
          href={`/app/library/${duplicate.primaryId}`}
          className="inline-flex min-h-11 items-center self-start rounded-md px-1 text-body font-semibold text-brand-foreground outline-hidden focus-ring hover:underline"
        >
          {t("openPrimary")}
        </Link>
      ) : null}
      {canEdit && hidden ? (
        <div className="flex flex-wrap gap-2">
          <Button
            type="button"
            variant="outline"
            size="lg"
            className="min-h-11"
            disabled={pending}
            onClick={() => run("make_primary")}
          >
            {t("makePrimary")}
          </Button>
          <Button
            type="button"
            variant="outline"
            size="lg"
            className="min-h-11"
            disabled={pending}
            onClick={() => run("not_duplicate")}
          >
            {t("notDuplicate")}
          </Button>
        </div>
      ) : null}
      {group ? (
        <MessageBar intent="success">
          {t("done")}
          {others !== null ? ` ${t("members", { count: others })}` : null}
        </MessageBar>
      ) : null}
      {error ? <ActionErrorBar error={error} /> : null}
    </div>
  );
}
