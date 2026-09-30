"use client";

import { useId, useState, useTransition } from "react";

import { useTranslations } from "next-intl";
import { useRouter } from "next/navigation";

import { Button } from "@/components/ui/button";
import {
  Drawer,
  DrawerBody,
  DrawerContent,
  DrawerDescription,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import { Input } from "@/components/ui/input";
import type { ActionErrorPayload } from "@/lib/actions/action-result";
import { updateLibraryAsset } from "@/lib/actions/library/assets.actions";
import {
  LIBRARY_CATEGORIES,
  type LibraryAssetView,
  type LibraryCategory,
  type UpdateAssetRequest,
} from "@/lib/actions/library/library.types";

import { ActionErrorBar } from "./action-error-bar";
import type { ProductOption } from "./filter-sheet";

const FIELD =
  "min-h-11 w-full rounded-sm border border-neutral-stroke1 bg-card px-3 text-body text-neutral-fg1 outline-hidden focus-ring hover:border-border-strong";

function parseTags(raw: string): string[] {
  return [
    ...new Set(
      raw
        .split(",")
        .map((tag) => tag.trim().slice(0, 40))
        .filter((tag) => tag.length > 0),
    ),
  ].slice(0, 20);
}

/**
 * Edit drawer body, loaded on demand by `AssetEditSheet`. Sends `If-Match`;
 * a stale write shows the reload message (FR-039).
 */
export default function AssetEditDrawer({
  asset,
  products,
  onClose,
  onSaved,
}: {
  asset: LibraryAssetView;
  products: ProductOption[];
  onClose: () => void;
  onSaved: () => void;
}) {
  const t = useTranslations("library");
  const router = useRouter();
  const ids = useId();
  const [category, setCategory] = useState<LibraryCategory>(asset.category);
  const [productName, setProductName] = useState(asset.productName ?? "");
  const [variant, setVariant] = useState(asset.variant ?? "");
  const [tags, setTags] = useState((asset.description?.tags ?? []).join(", "));
  const [sku, setSku] = useState(asset.skuClusterId ?? "");
  const [error, setError] = useState<ActionErrorPayload | null>(null);
  const [pending, startTransition] = useTransition();

  function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const patch: UpdateAssetRequest = {};
    if (category !== asset.category) patch.category = category;
    if (productName.trim() !== (asset.productName ?? "")) {
      patch.productName = productName.trim() || null;
    }
    if (variant.trim() !== (asset.variant ?? "")) {
      patch.variant = variant.trim() || null;
    }
    const nextTags = parseTags(tags);
    if (nextTags.join("\n") !== (asset.description?.tags ?? []).join("\n")) {
      patch.tags = nextTags;
    }
    if ((sku || null) !== (asset.skuClusterId ?? null)) {
      patch.skuClusterId = sku || null;
    }
    if (Object.keys(patch).length === 0) {
      onClose();
      return;
    }
    setError(null);
    startTransition(async () => {
      const result = await updateLibraryAsset(asset.id, asset.etag, patch);
      if (!result.ok) {
        setError(result.error);
        return;
      }
      onSaved();
      router.refresh();
    });
  }

  const field = (key: string, labelKey: string) => ({
    id: `${ids}-${key}`,
    label: (
      <label
        htmlFor={`${ids}-${key}`}
        className="text-body font-semibold text-neutral-fg1"
      >
        {t(labelKey)}
      </label>
    ),
  });
  const categoryField = field("category", "detail.fieldCategory");
  const nameField = field("name", "detail.fieldProductName");
  const variantField = field("variant", "detail.fieldVariant");
  const tagsField = field("tags", "detail.fieldTags");
  const skuField = field("sku", "detail.moveLabel");

  return (
    <Drawer open onOpenChange={(open) => (open ? undefined : onClose())}>
        <DrawerContent size="md">
          <DrawerHeader closeLabel={t("detail.cancel")}>
            <DrawerTitle>{t("detail.editTitle")}</DrawerTitle>
            <DrawerDescription>{t("detail.editDescription")}</DrawerDescription>
          </DrawerHeader>
          <form onSubmit={submit} className="flex min-h-0 flex-1 flex-col">
            <DrawerBody className="flex flex-col gap-4">
              <div className="flex flex-col gap-1">
                {categoryField.label}
                <select
                  id={categoryField.id}
                  className={FIELD}
                  value={category}
                  onChange={(e) => setCategory(e.target.value as LibraryCategory)}
                >
                  {LIBRARY_CATEGORIES.map((id) => (
                    <option key={id} value={id}>
                      {t(`category.${id}`)}
                    </option>
                  ))}
                </select>
              </div>
              <div className="flex flex-col gap-1">
                {nameField.label}
                <Input
                  id={nameField.id}
                  value={productName}
                  maxLength={80}
                  className="min-h-11"
                  onChange={(e) => setProductName(e.target.value)}
                />
              </div>
              <div className="flex flex-col gap-1">
                {variantField.label}
                <Input
                  id={variantField.id}
                  value={variant}
                  maxLength={80}
                  className="min-h-11"
                  onChange={(e) => setVariant(e.target.value)}
                />
              </div>
              <div className="flex flex-col gap-1">
                {tagsField.label}
                <Input
                  id={tagsField.id}
                  value={tags}
                  className="min-h-11"
                  aria-describedby={`${tagsField.id}-hint`}
                  onChange={(e) => setTags(e.target.value)}
                />
                <p
                  id={`${tagsField.id}-hint`}
                  className="text-caption text-neutral-fg3"
                >
                  {t("detail.fieldTagsHint")}
                </p>
              </div>
              <div className="flex flex-col gap-1">
                {skuField.label}
                <select
                  id={skuField.id}
                  className={FIELD}
                  value={sku}
                  onChange={(e) => setSku(e.target.value)}
                >
                  <option value="">{t("detail.moveNone")}</option>
                  {products.map((product) => (
                    <option key={product.id} value={product.id}>
                      {product.name}
                    </option>
                  ))}
                </select>
              </div>
              {error ? <ActionErrorBar error={error} /> : null}
            </DrawerBody>
            <DrawerFooter>
              <Button
                type="submit"
                variant="primary"
                size="lg"
                className="min-h-11 flex-1"
                disabled={pending}
              >
                {pending ? t("detail.saving") : t("detail.save")}
              </Button>
              <Button
                type="button"
                variant="outline"
                size="lg"
                className="min-h-11 flex-1"
                onClick={onClose}
              >
                {t("detail.cancel")}
              </Button>
            </DrawerFooter>
          </form>
        </DrawerContent>
    </Drawer>
  );
}
