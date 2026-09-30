"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";

import { Pencil } from "lucide-react";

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
        variant="outline"
        size="lg"
        className="min-h-11"
        onClick={() => {
          setSaved(false);
          setOpen(true);
        }}
        aria-haspopup="dialog"
        aria-expanded={open}
      >
        <Pencil aria-hidden />
        {t("edit")}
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
