"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";
import dynamic from "next/dynamic";

import { Check, Pencil, X } from "lucide-react";

import { Button } from "@/components/ui/button";
import type { BrandProfile } from "@/lib/actions/brand/brand.types";

import type { KitEditor } from "./kit-types";
import { useBilingual } from "./use-bilingual";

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
        <div>
          <h3 className="text-body font-semibold text-neutral-fg1">{t("do")}</h3>
          <ul className="mt-1 flex flex-col gap-1">
            {(profile.do ?? []).map((item, i) => (
              <li key={i} className="flex gap-2 text-body text-neutral-fg1">
                <Check
                  aria-hidden
                  strokeWidth={1.5}
                  className="mt-0.5 size-4 shrink-0 text-status-success-fg"
                />
                <span>{pick(item)}</span>
              </li>
            ))}
          </ul>
        </div>
        <div>
          <h3 className="text-body font-semibold text-neutral-fg1">{t("dont")}</h3>
          <ul className="mt-1 flex flex-col gap-1">
            {(profile.dont ?? []).map((item, i) => (
              <li key={i} className="flex gap-2 text-body text-neutral-fg1">
                <X
                  aria-hidden
                  strokeWidth={1.5}
                  className="mt-0.5 size-4 shrink-0 text-status-danger-fg"
                />
                <span>{pick(item)}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
      {editor ? (
        <Button
          type="button"
          variant="outline"
          size="lg"
          className="min-h-11 self-start"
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
