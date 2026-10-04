"use client";

import { useId, useState, useTransition } from "react";

import { useRouter } from "next/navigation";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import {
  isLibraryCategory,
  type LibraryAssetSummary,
} from "@/lib/actions/library/library.types";
import { splitSkuCluster } from "@/lib/actions/library/skus.actions";
import { cn } from "@/lib/utils";

import { ActionErrorBar } from "./action-error-bar";
import { AssetThumb } from "./asset-thumb";

/** Split dialog body, loaded on demand by `ProductSplitDialog`. */
export default function ProductSplitBody({
  skuId,
  members,
  onClose,
}: {
  skuId: string;
  members: LibraryAssetSummary[];
  onClose: () => void;
}) {
  const t = useTranslations("library.product");
  const tl = useTranslations("library");
  const td = useTranslations("library.detail");
  const router = useRouter();
  const ids = useId();
  const [selected, setSelected] = useState<string[]>([]);
  const [name, setName] = useState("");
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  const all = selected.length >= members.length;

  function toggle(id: string) {
    setSelected((current) =>
      current.includes(id) ? current.filter((x) => x !== id) : [...current, id],
    );
  }

  function submit() {
    if (selected.length === 0 || all) return;
    setError(null);
    startTransition(async () => {
      const result = await splitSkuCluster(skuId, {
        assetIds: selected,
        ...(name.trim() ? { name: name.trim() } : {}),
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
      <DialogContent className="max-w-[720px]">
        <DialogHeader>
          <DialogTitle>{t("splitTitle")}</DialogTitle>
          <DialogDescription>{t("splitBody")}</DialogDescription>
        </DialogHeader>
        <ul className="grid grid-cols-3 gap-2 sm:grid-cols-4">
          {members.map((member) => {
            const category = isLibraryCategory(member.category)
              ? member.category
              : "other";
            const label =
              member.productName?.trim() || tl(`category.${category}`);
            const checked = selected.includes(member.id);
            return (
              <li key={member.id}>
                <button
                  type="button"
                  role="checkbox"
                  aria-checked={checked}
                  aria-label={t("select", { name: label })}
                  onClick={() => toggle(member.id)}
                  className={cn(
                    "flex w-full flex-col overflow-hidden rounded-lg border-[3px] bg-card text-left outline-hidden focus-ring transition-colors duration-150 ease-jr",
                    checked
                      ? "border-clay-500"
                      : "border-transparent hover:border-neutral-stroke1",
                  )}
                >
                  <AssetThumb
                    src={member.thumb}
                    alt=""
                    hiddenLabel={tl("hiddenThumb")}
                    missingLabel={tl("noThumb")}
                  />
                  <span
                    className={cn(
                      "truncate px-1.5 py-1 text-caption",
                      checked
                        ? "bg-brand-subtle font-semibold text-brand-subtle-foreground"
                        : "text-neutral-fg2",
                    )}
                  >
                    {label}
                  </span>
                </button>
              </li>
            );
          })}
        </ul>
        <div className="flex flex-col gap-1">
          <label
            htmlFor={`${ids}-name`}
            className="text-body font-semibold text-neutral-fg1"
          >
            {t("splitName")}
          </label>
          <Input
            id={`${ids}-name`}
            value={name}
            maxLength={80}
            className="min-h-11"
            aria-describedby={`${ids}-name-hint`}
            onChange={(e) => setName(e.target.value)}
          />
          <p id={`${ids}-name-hint`} className="text-caption text-neutral-fg3">
            {t("splitNameHint")}
          </p>
        </div>
        {all && selected.length > 0 ? (
          <p className="text-body text-status-warning-fg">{t("splitAll")}</p>
        ) : null}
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
            disabled={pending || selected.length === 0 || all}
            onClick={submit}
          >
            {pending
              ? td("saving")
              : t("splitConfirm", { count: selected.length })}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
