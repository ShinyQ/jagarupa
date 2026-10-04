"use client";

import { useState, useTransition } from "react";

import dynamic from "next/dynamic";
import { useRouter } from "next/navigation";

import { RotateCcw, ShieldCheck, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import {
  confirmLibraryAssetSafety,
  deleteLibraryAsset,
} from "@/lib/actions/library/assets.actions";
import { reingestLibraryAsset } from "@/lib/actions/library/batches.actions";

import { ActionErrorBar } from "./action-error-bar";

const ConfirmDialog = dynamic(() => import("./confirm-dialog"), { ssr: false });

/** Delete with confirmation (FR-037); disabled with an explanation for demo sessions (FR-048). */
export function AssetDeleteButton({
  assetId,
  etag,
  demo,
}: {
  assetId: string;
  etag: string;
  demo: boolean;
}) {
  const t = useTranslations("library.detail");
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  function confirm() {
    setError(null);
    startTransition(async () => {
      const result = await deleteLibraryAsset(assetId, etag);
      if (!result.ok) {
        setError(result.error);
        setOpen(false);
        return;
      }
      setOpen(false);
      router.push("/app/library");
    });
  }

  return (
    <div className="flex flex-col gap-2">
      <Button
        type="button"
        variant="outline"
        size="lg"
        className="min-h-11 self-start text-status-danger-fg"
        disabled={demo}
        aria-describedby={demo ? `${assetId}-delete-demo` : undefined}
        onClick={() => setOpen(true)}
      >
        <Trash2 aria-hidden />
        {t("delete")}
      </Button>
      {demo ? (
        <p
          id={`${assetId}-delete-demo`}
          className="text-caption text-neutral-fg3"
        >
          {t("deleteDemo")}
        </p>
      ) : null}
      {error ? <ActionErrorBar error={error} /> : null}
      {open ? (
        <ConfirmDialog
          title={t("deleteTitle")}
          body={t("deleteBody")}
          confirmLabel={pending ? t("deleting") : t("deleteConfirm")}
          cancelLabel={t("cancel")}
          pending={pending}
          onConfirm={confirm}
          onClose={() => setOpen(false)}
        />
      ) : null}
    </div>
  );
}

/** Confirm a severity-2 safety flag (T061). */
export function SafetyConfirmButton({
  assetId,
  etag,
}: {
  assetId: string;
  etag: string;
}) {
  const t = useTranslations("library.detail");
  const router = useRouter();
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [done, setDone] = useState(false);
  const [pending, startTransition] = useTransition();

  function confirm() {
    setError(null);
    startTransition(async () => {
      const result = await confirmLibraryAssetSafety(assetId, etag);
      if (!result.ok) {
        setError(result.error);
        return;
      }
      setDone(true);
      router.refresh();
    });
  }

  return (
    <div className="flex flex-col gap-2">
      <Button
        type="button"
        variant="outline"
        size="lg"
        className="min-h-11 self-start"
        disabled={pending || done}
        onClick={confirm}
      >
        <ShieldCheck aria-hidden />
        {t("safetyConfirm")}
      </Button>
      {done ? (
        <MessageBar intent="success">{t("safetyConfirmed")}</MessageBar>
      ) : null}
      {error ? <ActionErrorBar error={error} /> : null}
    </div>
  );
}

/** "Proses ulang" for a failed or recategorized asset (FR-024). */
export function ReingestButton({ assetId }: { assetId: string }) {
  const t = useTranslations("library.detail");
  const router = useRouter();
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [started, setStarted] = useState(false);
  const [pending, startTransition] = useTransition();

  function start() {
    setError(null);
    startTransition(async () => {
      const result = await reingestLibraryAsset(assetId);
      if (!result.ok) {
        setError(result.error);
        return;
      }
      setStarted(true);
      router.refresh();
    });
  }

  return (
    <div className="flex flex-col gap-2">
      <Button
        type="button"
        variant="primary"
        size="lg"
        className="min-h-11 self-start"
        disabled={pending || started}
        onClick={start}
      >
        <RotateCcw aria-hidden />
        {t("reprocess")}
      </Button>
      {started ? (
        <MessageBar intent="success">{t("reprocessStarted")}</MessageBar>
      ) : null}
      {error ? <ActionErrorBar error={error} /> : null}
    </div>
  );
}
