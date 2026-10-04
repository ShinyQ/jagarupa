"use client";

import { useState } from "react";

import dynamic from "next/dynamic";

import { Pencil } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { MessageBar } from "@/components/ui/message-bar";
import type { LibraryAssetView } from "@/lib/actions/library/library.types";

import type { ProductOption } from "./filter-sheet";

const AssetEditDrawer = dynamic(() => import("./asset-edit-drawer"), {
  ssr: false,
});

/**
 * Edit category, product name, variant, tags and product membership
 * (FR-033, FR-034 move). The drawer loads on first open.
 */
export function AssetEditSheet({
  asset,
  products,
}: {
  asset: LibraryAssetView;
  products: ProductOption[];
}) {
  const t = useTranslations("library.detail");
  const [open, setOpen] = useState(false);
  const [saved, setSaved] = useState(false);

  return (
    <>
      {saved ? (
        <MessageBar intent="success" onDismiss={() => setSaved(false)}>
          {t("saved")}
        </MessageBar>
      ) : null}
      <Button
        type="button"
        variant="secondary"
        onClick={() => {
          setSaved(false);
          setOpen(true);
        }}
        aria-haspopup="dialog"
        aria-expanded={open}
        className="max-sm:size-11 max-sm:px-0"
      >
        <Pencil aria-hidden />
        <span className="max-sm:sr-only">{t("edit")}</span>
      </Button>
      {open ? (
        <AssetEditDrawer
          asset={asset}
          products={products}
          onClose={() => setOpen(false)}
          onSaved={() => {
            setOpen(false);
            setSaved(true);
          }}
        />
      ) : null}
    </>
  );
}
