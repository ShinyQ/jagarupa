"use client";

import { useState } from "react";

import dynamic from "next/dynamic";

import { Split } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import type { LibraryAssetSummary } from "@/lib/actions/library/library.types";

const ProductSplitBody = dynamic(() => import("./product-split-body"), {
  ssr: false,
});

/** Split selected photos into a new product (FR-034, US3-4). The dialog loads on first open. */
export function ProductSplitDialog({
  skuId,
  members,
}: {
  skuId: string;
  members: LibraryAssetSummary[];
}) {
  const t = useTranslations("library.product");
  const [open, setOpen] = useState(false);
  return (
    <>
      <Button
        type="button"
        variant="outline"
        size="lg"
        className="min-h-11"
        disabled={members.length < 2}
        onClick={() => setOpen(true)}
        aria-haspopup="dialog"
        aria-expanded={open}
      >
        <Split aria-hidden />
        {t("split")}
      </Button>
      {open ? (
        <ProductSplitBody
          skuId={skuId}
          members={members}
          onClose={() => setOpen(false)}
        />
      ) : null}
    </>
  );
}
