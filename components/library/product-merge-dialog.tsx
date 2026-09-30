"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";

import { Merge } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { SkuCluster } from "@/lib/actions/library/library.types";

const ProductMergeBody = dynamic(() => import("./product-merge-body"), {
  ssr: false,
});

/** Merge this product into a chosen target (FR-034, US3-3). The dialog loads on first open. */
export function ProductMergeDialog({
  product,
  others,
}: {
  product: SkuCluster;
  others: SkuCluster[];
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
        onClick={() => setOpen(true)}
        aria-haspopup="dialog"
        aria-expanded={open}
      >
        <Merge aria-hidden />
        {t("merge")}
      </Button>
      {open ? (
        <ProductMergeBody
          product={product}
          others={others}
          onClose={() => setOpen(false)}
        />
      ) : null}
    </>
  );
}
