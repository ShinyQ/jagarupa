"use client";

import { useId, useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import Link from "next/link";
import { useRouter } from "next/navigation";

import { ImageUp } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import {
  isLibraryCategory,
  type LibraryAssetSummary,
  type SkuCluster,
} from "@/lib/actions/library/library.types";
import { updateSkuCluster } from "@/lib/actions/library/skus.actions";

import { ActionErrorBar } from "./action-error-bar";
import { AssetThumb } from "./asset-thumb";
import { ProductMergeDialog } from "./product-merge-dialog";
import { ProductSplitDialog } from "./product-split-dialog";
import { QualityBadge } from "./quality-badge";

/** Product (SKU cluster) operations: rename, set cover, merge, split (FR-034, US3). */
export function ProductDetail({
  product,
  others,
  members,
  canEdit,
}: {
  product: SkuCluster;
  others: SkuCluster[];
  members: LibraryAssetSummary[];
  canEdit: boolean;
}) {
  const t = useTranslations("library.product");
  const tl = useTranslations("library");
  const td = useTranslations("library.detail");
  const router = useRouter();
  const ids = useId();
  const [name, setName] = useState(product.name);
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [saved, setSaved] = useState(false);
  const [pending, startTransition] = useTransition();

  function save(patch: { name?: string; coverAssetId?: string }) {
    setError(null);
    setSaved(false);
    startTransition(async () => {
      const result = await updateSkuCluster(product.id, product.etag, patch);
      if (!result.ok) {
        setError(result.error);
        return;
      }
      setSaved(true);
      router.refresh();
    });
  }

  function rename(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = name.trim();
    if (!trimmed || trimmed === product.name) return;
    save({ name: trimmed });
  }

  return (
    <div className="flex flex-col gap-4">
      {canEdit ? (
        <Card className="flex flex-col gap-3 p-4">
          <form onSubmit={rename} className="flex flex-col gap-1">
            <label
              htmlFor={`${ids}-name`}
              className="text-body font-semibold text-neutral-fg1"
            >
              {t("renameLabel")}
            </label>
            <div className="flex flex-col gap-2 sm:flex-row">
              <Input
                id={`${ids}-name`}
                value={name}
                maxLength={80}
                required
                className="min-h-11 flex-1"
                onChange={(e) => setName(e.target.value)}
              />
              <Button
                type="submit"
                variant="primary"
                size="lg"
                className="min-h-11"
                disabled={pending || !name.trim() || name.trim() === product.name}
              >
                {pending ? td("saving") : t("rename")}
              </Button>
            </div>
          </form>
          <div className="flex flex-wrap gap-2">
            <ProductMergeDialog product={product} others={others} />
            <ProductSplitDialog skuId={product.id} members={members} />
          </div>
          {saved ? <MessageBar intent="success">{t("saved")}</MessageBar> : null}
          {error ? <ActionErrorBar error={error} /> : null}
        </Card>
      ) : null}

      <section aria-labelledby="product-members" className="flex flex-col gap-2">
        <h2
          id="product-members"
          className="text-subtitle font-semibold text-neutral-fg1"
        >
          {t("members")}
        </h2>
        <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-4">
          {members.map((member) => {
            const category = isLibraryCategory(member.category)
              ? member.category
              : "other";
            const categoryLabel = tl(`category.${category}`);
            const label = member.productName?.trim() || categoryLabel;
            const isCover = product.coverAssetId === member.id;
            return (
              <li
                key={member.id}
                className="flex flex-col overflow-hidden rounded-lg border border-neutral-stroke2 bg-card"
              >
                <Link
                  href={`/app/library/${member.id}`}
                  aria-label={tl("open", { name: label })}
                  className="flex flex-col outline-hidden focus-ring hover:bg-subtle-hover"
                >
                  <AssetThumb
                    src={member.thumb}
                    alt={tl("cardAlt", { category: categoryLabel, name: label })}
                    hiddenLabel={tl("hiddenThumb")}
                    missingLabel={tl("noThumb")}
                  />
                  <span className="flex flex-wrap items-center gap-1 p-2">
                    {member.variant ? (
                      <span className="truncate text-caption text-neutral-fg2">
                        {member.variant}
                      </span>
                    ) : null}
                    {member.qualityBand ? (
                      <QualityBadge band={member.qualityBand} />
                    ) : null}
                    {isCover ? (
                      <Badge appearance="tint" color="brand" size="sm">
                        {t("cover")}
                      </Badge>
                    ) : null}
                  </span>
                </Link>
                {canEdit && !isCover ? (
                  <div className="px-2 pb-2">
                    <Button
                      type="button"
                      variant="subtle"
                      className="min-h-11 w-full"
                      disabled={pending}
                      onClick={() => save({ coverAssetId: member.id })}
                    >
                      <ImageUp aria-hidden />
                      {t("setCover")}
                    </Button>
                  </div>
                ) : null}
              </li>
            );
          })}
        </ul>
      </section>
    </div>
  );
}
