"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";

import { Check, Pencil, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { BrandProfile } from "@/lib/actions/brand/brand.types";
import { cn } from "@/lib/utils";

import type { KitEditor } from "./kit-types";
import { useBilingual } from "./use-bilingual";
import { ICON_STROKE, ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

const DoDontEdit = dynamic(() => import("./do-dont-edit"), { ssr: false });

/** Five do and five don't bullets in Bahasa (FR-022). */
export function DoDontSection({
  profile,
  editor,
}: {
  profile: BrandProfile;
  editor?: KitEditor;
}) {
  const t = useTranslations("brand.doDont");
  const pick = useBilingual();
  const [open, setOpen] = useState(false);

  return (
    <div className="flex flex-col gap-3">
      <div className="grid gap-3 md:grid-cols-2">
        <Column
          title={t("do")}
          tone="do"
          items={(profile.do ?? []).map(pick)}
        />
        <Column
          title={t("dont")}
          tone="dont"
          items={(profile.dont ?? []).map(pick)}
        />
      </div>
      {editor ? (
        <Button
          type="button"
          variant="outline"
          className="self-start"
          disabled={editor.pending}
          onClick={() => setOpen(true)}
        >
          <Pencil aria-hidden />
          {t("editTitle")}
        </Button>
      ) : null}
      {open && editor ? (
        <DoDontEdit profile={profile} editor={editor} onClose={() => setOpen(false)} />
      ) : null}
    </div>
  );
}

/** One do or don't column: a teal or crimson header block over a white list. */
function Column({
  title,
  tone,
  items,
}: {
  title: string;
  tone: "do" | "dont";
  items: string[];
}) {
  const Icon = tone === "do" ? Check : X;
  return (
    <div className="flex min-w-0 flex-col overflow-hidden rounded-lg border border-neutral-stroke2">
      <h3
        className={cn(
          "flex items-center gap-2 px-4 py-3 text-subtitle text-white",
          tone === "do" ? "bg-teal-500" : "bg-crimson",
        )}
      >
        <Icon aria-hidden strokeWidth={ICON_STROKE_BOLD} className="size-5 shrink-0" />
        {title}
      </h3>
      <ul className="flex flex-col divide-y divide-neutral-stroke2">
        {items.map((item, i) => (
          <li key={i} className="flex gap-3 px-4 py-3 text-body text-neutral-fg1">
            <Icon
              aria-hidden
              strokeWidth={ICON_STROKE}
              className={cn(
                "mt-0.5 size-4 shrink-0",
                tone === "do" ? "text-status-success-fg" : "text-status-danger-fg",
              )}
            />
            <span className="min-w-0">{item}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
