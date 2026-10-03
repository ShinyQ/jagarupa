"use client";

import { useState } from "react";

import dynamic from "next/dynamic";

import { FlaskConical } from "lucide-react";
import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import type { EngineSelection, ImageEngineList } from "@/lib/types/images";

import { EnginePicker } from "./engine-picker";

const EngineProbeDialog = dynamic(() => import("./engine-probe-dialog"), {
  ssr: false,
});

/**
 * Picker plus "Coba mesin" (FR-058): the probe dialog loads on first open.
 * Shows the same selector 006 hosts on the Studio create screen.
 */
export function EngineProbeLauncher({
  catalog,
  canStart,
}: {
  catalog: ImageEngineList;
  canStart: boolean;
}) {
  const t = useTranslations("images.probe");
  const [selection, setSelection] = useState<EngineSelection | null>(null);
  const [open, setOpen] = useState(false);
  const engineId = selection?.imageEngine ?? null;
  const ready = canStart && engineId !== null && selection?.canStart === true;

  return (
    <div className="flex flex-col gap-4">
      <EnginePicker catalog={catalog} onChange={setSelection} />
      {canStart ? (
        <Button
          type="button"
          variant="primary"
          size="lg"
          className="min-h-11 w-full sm:w-auto sm:self-start"
          disabled={!ready}
          aria-haspopup="dialog"
          aria-expanded={open}
          onClick={() => setOpen(true)}
        >
          <FlaskConical aria-hidden />
          {t("open")}
        </Button>
      ) : null}
      {open && engineId ? (
        <EngineProbeDialog
          engineId={engineId}
          allowFallback={selection?.allowFallback ?? false}
          onClose={() => setOpen(false)}
        />
      ) : null}
    </div>
  );
}
