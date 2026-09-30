"use client";

import { useState } from "react";

import dynamic from "next/dynamic";

import { ListOrdered } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { PackCard } from "@/lib/types/listing-pack";

import { usePackText } from "./use-pack-text";

// The sheet (Radix dialog) loads on the first tap to keep the pack page light.
const UploadGuideSheet = dynamic(() => import("./upload-guide-sheet").then((m) => m.UploadGuideSheet), {
  ssr: false,
});

/** "Cara upload" trigger; the numbered steps sheet mounts on demand (FR-052). */
export function UploadGuideButton({ card }: { card: PackCard }) {
  const { t, guide } = usePackText();
  const [open, setOpen] = useState(false);
  const [mounted, setMounted] = useState(false);
  if (!card.uploadGuideKey || !guide(card.uploadGuideKey)) return null;

  return (
    <>
      <Button
        type="button"
        variant="outline"
        className="min-h-11 md:min-h-8"
        aria-haspopup="dialog"
        onClick={() => {
          setMounted(true);
          setOpen(true);
        }}
      >
        <ListOrdered aria-hidden />
        {t("listingPack.card.uploadGuide")}
      </Button>
      {mounted ? <UploadGuideSheet card={card} open={open} onOpenChange={setOpen} /> : null}
    </>
  );
}
