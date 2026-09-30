"use client";

import { useId, useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import type { SkuCluster } from "@/lib/actions/library/library.types";
import { mergeSkuClusters } from "@/lib/actions/library/skus.actions";

import { ActionErrorBar } from "./action-error-bar";

const FIELD =
  "min-h-11 w-full rounded-sm border border-neutral-stroke1 bg-card px-3 text-body text-neutral-fg1 outline-hidden focus-ring hover:border-border-strong";

/** Merge dialog body, loaded on demand by `ProductMergeDialog`. */
export default function ProductMergeBody({
  product,
  others,
  onClose,
}: {
  product: SkuCluster;
  others: SkuCluster[];
  onClose: () => void;
}) {
  const t = useTranslations("library.product");
  const td = useTranslations("library.detail");
  const router = useRouter();
  const ids = useId();
  const [targetId, setTargetId] = useState(others[0]?.id ?? "");
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  function submit() {
    if (!targetId) return;
    setError(null);
    startTransition(async () => {
      const result = await mergeSkuClusters({
        targetId,
        sourceIds: [product.id],
      });
      if (!result.ok) {
        setError(result.error);
        return;
      }
      onClose();
      router.push(`/app/library/products/${result.data.id}`);
    });
  }

  return (
    <Dialog open onOpenChange={(next) => (next ? undefined : onClose())}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t("mergeTitle")}</DialogTitle>
          <DialogDescription>
            {t("mergeBody", { name: product.name })}
          </DialogDescription>
        </DialogHeader>
        {others.length === 0 ? (
          <p className="text-body text-neutral-fg2">{t("mergeNone")}</p>
        ) : (
          <div className="flex flex-col gap-1">
            <label
              htmlFor={`${ids}-target`}
              className="text-body font-semibold text-neutral-fg1"
            >
              {t("mergeTarget")}
            </label>
            <select
              id={`${ids}-target`}
              className={FIELD}
              value={targetId}
              onChange={(e) => setTargetId(e.target.value)}
            >
              {others.map((other) => (
                <option key={other.id} value={other.id}>
                  {other.name}
                </option>
              ))}
            </select>
          </div>
        )}
        {error ? <ActionErrorBar error={error} /> : null}
        <DialogFooter>
          <Button
            type="button"
            variant="outline"
            size="lg"
            className="min-h-11"
            onClick={onClose}
          >
            {td("cancel")}
          </Button>
          <Button
            type="button"
            variant="primary"
            size="lg"
            className="min-h-11"
            disabled={pending || !targetId}
            onClick={submit}
          >
            {pending ? td("saving") : t("mergeConfirm")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
