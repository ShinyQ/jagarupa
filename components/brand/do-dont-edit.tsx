"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import {
  Drawer,
  DrawerBody,
  DrawerClose,
  DrawerContent,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import { Input } from "@/components/ui/input";
import { ValidationMessage } from "@/components/ui/validation-message";
import type { BrandProfile, KitDraftPatch } from "@/lib/actions/brand/brand.types";

import type { KitEditor } from "./kit-types";

function five(values: string[]): string[] {
  return Array.from({ length: 5 }, (_, i) => values[i] ?? "");
}

/** Edit the do and don't bullets and extra banned words (FR-023, FR-033). */
export default function DoDontEdit({
  profile,
  editor,
  onClose,
}: {
  profile: BrandProfile;
  editor: KitEditor;
  onClose: () => void;
}) {
  const t = useTranslations("brand.doDont");
  const tb = useTranslations("brand");
  const initialDo = five((profile.do ?? []).map((d) => d.id));
  const initialDont = five((profile.dont ?? []).map((d) => d.id));
  const initialBanned = (profile.bannedTerms?.custom ?? []).join(", ");
  const [doItems, setDoItems] = useState(initialDo);
  const [dontItems, setDontItems] = useState(initialDont);
  const [banned, setBanned] = useState(initialBanned);
  const [saving, setSaving] = useState(false);

  const valid = [...doItems, ...dontItems].every((item) => item.trim().length > 0);

  async function save() {
    if (!valid) return;
    const patch: KitDraftPatch = {};
    const nextDo = doItems.map((d) => d.trim());
    const nextDont = dontItems.map((d) => d.trim());
    if (nextDo.join("\n") !== initialDo.join("\n")) patch.do = nextDo;
    if (nextDont.join("\n") !== initialDont.join("\n")) patch.dont = nextDont;
    const terms = banned
      .split(",")
      .map((term) => term.trim())
      .filter(Boolean)
      .slice(0, 50);
    if (terms.join(", ") !== initialBanned) patch.customBannedTerms = terms;
    if (Object.keys(patch).length === 0) {
      onClose();
      return;
    }
    setSaving(true);
    const ok = await editor.patch(patch);
    setSaving(false);
    if (ok) onClose();
  }

  const list = (
    label: string,
    items: string[],
    setItems: (next: string[]) => void,
    prefix: string,
  ) => (
    <fieldset className="flex flex-col gap-2">
      <legend className="text-body font-semibold text-neutral-fg1">{label}</legend>
      {items.map((value, i) => (
        <Input
          key={`${prefix}-${i}`}
          aria-label={`${label}: ${t("item", { n: i + 1 })}`}
          value={value}
          maxLength={120}
          onChange={(e) => {
            const next = [...items];
            next[i] = e.target.value;
            setItems(next);
          }}
          className="h-11"
        />
      ))}
    </fieldset>
  );

  return (
    <Drawer open onOpenChange={(open) => (open ? undefined : onClose())}>
      <DrawerContent size="md">
        <DrawerHeader>
          <DrawerTitle>{t("editTitle")}</DrawerTitle>
        </DrawerHeader>
        <DrawerBody className="flex flex-col gap-5">
          {list(t("do"), doItems, setDoItems, "do")}
          {list(t("dont"), dontItems, setDontItems, "dont")}
          {!valid ? <ValidationMessage message={t("required")} /> : null}
          <div className="flex flex-col gap-1">
            <label htmlFor="kit-banned" className="text-body font-semibold text-neutral-fg1">
              {t("banned")}
            </label>
            <Input
              id="kit-banned"
              value={banned}
              onChange={(e) => setBanned(e.target.value)}
              aria-describedby="kit-banned-hint"
              className="h-11"
            />
            <p id="kit-banned-hint" className="text-caption text-neutral-fg2">
              {t("bannedHint")}
            </p>
          </div>
        </DrawerBody>
        <DrawerFooter>
          <Button
            type="button"
            variant="primary"
            size="lg"
            className="min-h-11"
            disabled={!valid || saving || editor.pending}
            onClick={save}
          >
            {saving ? tb("saving") : tb("save")}
          </Button>
          <DrawerClose asChild>
            <Button type="button" variant="outline" size="lg" className="min-h-11">
              {tb("cancel")}
            </Button>
          </DrawerClose>
        </DrawerFooter>
      </DrawerContent>
    </Drawer>
  );
}
