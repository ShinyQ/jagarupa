"use client";

import { useId, useState, useTransition } from "react";

import Link from "next/link";
import { useRouter } from "next/navigation";

import { ImageUp } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { MessageBar } from "@/components/ui/message-bar";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import {
  isLibraryCategory,
  type LibraryAssetSummary,
  type QualityBand,
  type SkuCluster,
} from "@/lib/actions/library/library.types";
import { updateSkuCluster } from "@/lib/actions/library/skus.actions";
import { cn } from "@/lib/utils";

import { ActionErrorBar } from "./action-error-bar";
import { AssetThumb } from "./asset-thumb";
import { PhotoPill, PhotoPills, type PhotoPillTone } from "./photo-pill";
import { ProductMergeDialog } from "./product-merge-dialog";
import { ProductSplitDialog } from "./product-split-dialog";

const BAND_TONE: Record<QualityBand, PhotoPillTone> = {
  good: "ok",
  fair: "review",
  poor: "blocked",
};

function isBand(value: unknown): value is QualityBand {
  return value === "good" || value === "fair" || value === "poor";
}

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
    <div className="flex flex-col gap-6">
      <section
        aria-labelledby="product-members"
        className="flex flex-col gap-3"
      >
        <h2 id="product-members" className="text-title3 text-neutral-fg1">
          {t("members")}
        </h2>
        <ul className="grid grid-cols-2 gap-x-3 gap-y-5 sm:grid-cols-3 md:gap-x-4 lg:grid-cols-4">
          {members.map((member) => {
            const category = isLibraryCategory(member.category)
              ? member.category
              : "other";
            const categoryLabel = tl(`category.${category}`);
            const label = member.productName?.trim() || categoryLabel;
            const isCover = product.coverAssetId === member.id;
            const band = isBand(member.qualityBand) ? member.qualityBand : null;
            return (
              <li key={member.id} className="flex flex-col gap-2">
                <Link
                  href={`/app/library/${member.id}`}
                  aria-label={tl("open", { name: label })}
                  className="group flex flex-col gap-2 rounded-lg outline-hidden focus-ring"
                >
                  <div
                    className={cn(
                      "relative overflow-hidden rounded-lg bg-neutral-bg3 transition-opacity duration-150 ease-jr group-hover:opacity-90 motion-reduce:transition-none",
                      isCover && "outline-3 -outline-offset-3 outline-clay-500",
                    )}
                  >
                    <AssetThumb
                      src={member.thumb}
                      alt={tl("cardAlt", {
                        category: categoryLabel,
                        name: label,
                      })}
                      hiddenLabel={tl("hiddenThumb")}
                      missingLabel={tl("noThumb")}
                    />
                    {band || isCover ? (
                      <PhotoPills>
                        {isCover ? <PhotoPill>{t("cover")}</PhotoPill> : null}
                        {band ? (
                          <PhotoPill
                            tone={BAND_TONE[band]}
                            aria-label={tl("band.label", {
                              band: tl(`band.${band}`),
                            })}
                          >
                            {tl(`band.${band}`)}
                          </PhotoPill>
                        ) : null}
                      </PhotoPills>
                    ) : null}
                  </div>
                  {member.variant ? (
                    <span className="truncate px-0.5 text-caption text-neutral-fg2">
                      {member.variant}
                    </span>
                  ) : null}
                </Link>
                {canEdit && !isCover ? (
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    className="h-11 w-full"
                    disabled={pending}
                    onClick={() => save({ coverAssetId: member.id })}
                  >
                    <ImageUp aria-hidden />
                    {t("setCover")}
                  </Button>
                ) : null}
              </li>
            );
          })}
        </ul>
      </section>
      {canEdit ? (
        <Card className="flex flex-col gap-4 p-4 md:p-5">
          <form onSubmit={rename} className="flex flex-col gap-1">
            <label
              htmlFor={`${ids}-name`}
              className="text-subtitle text-neutral-fg1"
            >
              {t("renameLabel")}
            </label>
            <div className="flex flex-col gap-2 sm:flex-row">
              <Input
                id={`${ids}-name`}
                value={name}
                maxLength={80}
                required
                className="flex-1"
                onChange={(e) => setName(e.target.value)}
              />
              <Button
                type="submit"
                variant="primary"
                disabled={
                  pending || !name.trim() || name.trim() === product.name
                }
              >
                {pending ? td("saving") : t("rename")}
              </Button>
            </div>
          </form>
          <div className="flex flex-wrap gap-2">
            <ProductMergeDialog product={product} others={others} />
            <ProductSplitDialog skuId={product.id} members={members} />
          </div>
          {saved ? (
            <MessageBar intent="success">{t("saved")}</MessageBar>
          ) : null}
          {error ? <ActionErrorBar error={error} /> : null}
        </Card>
      ) : null}
    </div>
  );
}
