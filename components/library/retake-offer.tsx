"use client";

import { useCallback, useEffect, useState, useTransition } from "react";

import dynamic from "next/dynamic";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import {
  deleteLibraryAsset,
  getLibraryAsset,
} from "@/lib/actions/library/assets.actions";
import type { LibraryAssetView } from "@/lib/actions/library/library.types";
import type { UploadItem } from "@/lib/hooks/use-library-upload";
import { localizeError } from "@/lib/i18n/error-message";

const ConfirmDialog = dynamic(() => import("./confirm-dialog"), { ssr: false });

type Comparison =
  | { kind: "loading" }
  | {
      kind: "better";
      oldAsset: LibraryAssetView;
      newScore: number;
      oldScore: number;
    }
  | { kind: "notBetter"; newScore: number; oldScore: number }
  | { kind: "none" };

/**
 * Retake result (FR-036, US2-3): when the new photo scores higher, offer
 * "Ganti foto lama", which deletes the old asset only after confirmation.
 * Demo sessions cannot delete, so both photos are kept.
 */
export default function RetakeOffer({
  oldId,
  newItem,
  demo,
}: {
  oldId: string;
  newItem: UploadItem | null;
  demo: boolean;
}) {
  const t = useTranslations("library.retake");
  const te = useTranslations("errors");
  const [comparison, setComparison] = useState<Comparison>({ kind: "loading" });
  const [confirmOpen, setConfirmOpen] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const [replaced, setReplaced] = useState(false);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  const newId = newItem?.assetId ?? null;
  const usable =
    newItem?.result &&
    newItem.result.status !== "failed" &&
    newItem.result.status !== "quarantined";

  const compare = useCallback(async () => {
    if (!newId || !usable) {
      setComparison({ kind: "none" });
      return;
    }
    const [fresh, old] = await Promise.all([
      getLibraryAsset(newId),
      getLibraryAsset(oldId),
    ]);
    if (!fresh.ok || !old.ok || !fresh.data.quality || !old.data.quality) {
      setComparison({ kind: "none" });
      return;
    }
    const newScore = fresh.data.quality.score;
    const oldScore = old.data.quality.score;
    setComparison(
      newScore > oldScore
        ? { kind: "better", oldAsset: old.data, newScore, oldScore }
        : { kind: "notBetter", newScore, oldScore },
    );
  }, [newId, oldId, usable]);

  useEffect(() => {
    void compare();
  }, [compare]);

  function replace(oldAsset: LibraryAssetView) {
    setError(null);
    startTransition(async () => {
      const result = await deleteLibraryAsset(oldAsset.id, oldAsset.etag);
      if (!result.ok) {
        setError(result.error);
        setConfirmOpen(false);
        return;
      }
      setConfirmOpen(false);
      setReplaced(true);
    });
  }

  if (comparison.kind === "loading") {
    return <p className="text-body text-neutral-fg2">{t("checking")}</p>;
  }
  if (comparison.kind === "none" || dismissed) return null;
  if (comparison.kind === "notBetter") {
    return (
      <MessageBar intent="info" layout="multiline">
        {t("notBetter", {
          newScore: comparison.newScore,
          oldScore: comparison.oldScore,
        })}
      </MessageBar>
    );
  }
  if (replaced) {
    return <MessageBar intent="success">{t("replaced")}</MessageBar>;
  }

  const { oldAsset } = comparison;
  return (
    <>
      <MessageBar
        intent="success"
        layout="multiline"
        title={t("offerTitle")}
        actions={
          demo ? undefined : (
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                variant="primary"
                className="min-h-11"
                onClick={() => setConfirmOpen(true)}
              >
                {t("replace")}
              </Button>
              <Button
                type="button"
                variant="outline"
                className="min-h-11"
                onClick={() => setDismissed(true)}
              >
                {t("keepBoth")}
              </Button>
            </div>
          )
        }
      >
        {t("offerBody", {
          newScore: comparison.newScore,
          oldScore: comparison.oldScore,
        })}
        {demo ? <span className="block">{t("demoKeep")}</span> : null}
      </MessageBar>
      {error ? (
        <MessageBar intent="error">{localizeError(te, error)}</MessageBar>
      ) : null}
      {confirmOpen ? (
        <ConfirmDialog
          title={t("confirmTitle")}
          body={t("confirmBody")}
          confirmLabel={t("confirm")}
          cancelLabel={t("keepBoth")}
          pending={pending}
          onConfirm={() => replace(oldAsset)}
          onClose={() => setConfirmOpen(false)}
        />
      ) : null}
    </>
  );
}
