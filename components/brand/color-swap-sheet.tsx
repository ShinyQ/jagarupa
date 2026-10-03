"use client";

import { useState } from "react";

import { useLocale, useTranslations } from "next-intl";

import { Check } from "lucide-react";

import { Button } from "@/components/ui/button";
import {
  Drawer,
  DrawerBody,
  DrawerClose,
  DrawerContent,
  DrawerDescription,
  DrawerFooter,
  DrawerHeader,
  DrawerTitle,
} from "@/components/ui/drawer";
import { Input } from "@/components/ui/input";
import {
  type BrandProfile,
  HEX_PATTERN,
  type PaletteColor,
} from "@/lib/actions/brand/brand.types";
import { contrastRatio } from "@/lib/brand/contrast";
import { cn } from "@/lib/utils";

import { ContrastBadge } from "./contrast-badge";
import { CustomColorField } from "./custom-color-field";
import type { KitEditor } from "./kit-types";
import { paletteExtremes } from "./palette-utils";
import { ICON_STROKE_BOLD } from "@/components/ui/icon-stroke";

type Choice = { kind: "candidate"; index: number } | { kind: "custom" };

/**
 * Swap a palette role among the extracted candidates or pick a custom color,
 * with contrast recomputed on every change (FR-032). Loaded on first open.
 */
export default function ColorSwapSheet({
  color,
  profile,
  editor,
  onClose,
}: {
  color: PaletteColor;
  profile: BrandProfile;
  editor: KitEditor;
  onClose: () => void;
}) {
  const t = useTranslations("brand.palette");
  const tc = useTranslations("brand.contrast");
  const tb = useTranslations("brand");
  const locale = useLocale();
  const candidates = profile.palette?.candidates ?? [];
  const current = candidates.find((c) => c.hex === color.hex);
  const [choice, setChoice] = useState<Choice>(
    current ? { kind: "candidate", index: current.index } : { kind: "custom" },
  );
  const [customHex, setCustomHex] = useState(color.hex);
  const [nameId, setNameId] = useState("");
  const [saving, setSaving] = useState(false);

  const others = (profile.palette?.colors ?? []).filter((c) => c.key !== color.key);
  const { dark, light } = paletteExtremes(others.length > 0 ? others : profile.palette?.colors);
  const hex =
    choice.kind === "candidate"
      ? (candidates.find((c) => c.index === choice.index)?.hex ?? color.hex)
      : customHex;
  const valid = HEX_PATTERN.test(hex);
  const role = t(`role.${color.role}`);
  const colorName = locale === "en" ? color.nameEn : color.nameId;

  async function apply() {
    if (!valid) return;
    setSaving(true);
    const ok = await editor.patch({
      palette: {
        assign: [
          choice.kind === "candidate"
            ? { key: color.key, role: color.role, candidateIndex: choice.index }
            : {
                key: color.key,
                role: color.role,
                customHex: customHex.toUpperCase(),
                ...(nameId.trim() ? { nameId: nameId.trim() } : {}),
              },
        ],
      },
    });
    setSaving(false);
    if (ok) onClose();
  }

  return (
    <Drawer open onOpenChange={(open) => (open ? undefined : onClose())}>
      <DrawerContent size="md">
        <DrawerHeader>
          <DrawerTitle>{t("swapTitle", { role })}</DrawerTitle>
          <DrawerDescription>{t("swapDescription")}</DrawerDescription>
        </DrawerHeader>
        <DrawerBody className="flex flex-col gap-5">
          <div
            className="flex items-center gap-3 rounded-lg bg-neutral-bg3 p-3"
            aria-live="polite"
          >
            <span
              aria-hidden
              className="size-14 shrink-0 rounded-md border border-neutral-stroke1"
              style={{ backgroundColor: valid ? hex : "transparent" }}
            />
            <div className="flex min-w-0 flex-col gap-1">
              <span className="text-body font-semibold text-neutral-fg1">{colorName}</span>
              <span className="font-mono text-caption text-neutral-fg2">{hex}</span>
            </div>
          </div>

          {valid ? (
            <div className="flex flex-col gap-2">
              {[light, dark].map((surface) => (
                <div key={surface.hex} className="flex flex-wrap items-center gap-2">
                  <span
                    aria-hidden
                    className="inline-flex h-9 min-w-12 items-center justify-center rounded-full border border-neutral-stroke2 px-3 font-display text-body font-bold"
                    style={{ backgroundColor: surface.hex, color: hex }}
                  >
                    {t("pairSample")}
                  </span>
                  <span className="text-caption text-neutral-fg2">
                    {tc("against", { name: surface.name })}
                  </span>
                  <ContrastBadge ratio={contrastRatio(hex, surface.hex)} />
                </div>
              ))}
              {Math.max(
                contrastRatio(hex, light.hex) ?? 0,
                contrastRatio(hex, dark.hex) ?? 0,
              ) < 4.5 ? (
                <p className="text-caption text-neutral-fg2">{tc("failHint")}</p>
              ) : null}
            </div>
          ) : null}

          {candidates.length > 0 ? (
            <fieldset>
              <legend className="text-body font-semibold text-neutral-fg1">
                {t("candidates")}
              </legend>
              <div className="mt-2 grid grid-cols-4 gap-2 sm:grid-cols-8">
                {candidates.map((candidate) => {
                  const selected =
                    choice.kind === "candidate" && choice.index === candidate.index;
                  return (
                    <button
                      key={candidate.index}
                      type="button"
                      aria-pressed={selected}
                      aria-label={t("candidate", { hex: candidate.hex })}
                      onClick={() => setChoice({ kind: "candidate", index: candidate.index })}
                      className={cn(
                        "relative flex aspect-square min-h-11 items-center justify-center rounded-md border border-neutral-stroke1 focus-ring",
                        selected
                          ? "outline-3 outline-offset-2 outline-primary"
                          : "outline-hidden hover:border-border-strong",
                      )}
                      style={{ backgroundColor: candidate.hex }}
                    >
                      {selected ? (
                        <span className="inline-flex size-6 items-center justify-center rounded-full border border-neutral-stroke1 bg-card">
                          <Check aria-hidden strokeWidth={ICON_STROKE_BOLD} className="size-4 text-brand-foreground" />
                        </span>
                      ) : null}
                    </button>
                  );
                })}
              </div>
            </fieldset>
          ) : null}

          <fieldset className="flex flex-col gap-3">
            <legend className="sr-only">{t("custom")}</legend>
            <Button
              type="button"
              variant={choice.kind === "custom" ? "primary" : "outline"}
              aria-pressed={choice.kind === "custom"}
              className="min-h-11 self-start"
              onClick={() => setChoice({ kind: "custom" })}
            >
              {t("custom")}
            </Button>
            {choice.kind === "custom" ? (
              <>
                <CustomColorField value={customHex} onChange={setCustomHex} />
                <div className="flex flex-col gap-1">
                  <label
                    htmlFor="kit-color-name"
                    className="text-body font-semibold text-neutral-fg1"
                  >
                    {t("name")}
                  </label>
                  <Input
                    id="kit-color-name"
                    value={nameId}
                    maxLength={40}
                    onChange={(e) => setNameId(e.target.value)}
                    className="h-11"
                  />
                </div>
              </>
            ) : null}
          </fieldset>
        </DrawerBody>
        <DrawerFooter>
          <Button
            type="button"
            variant="primary"
            size="lg"
            className="min-h-11"
            disabled={!valid || saving || editor.pending}
            onClick={apply}
          >
            {saving ? tb("saving") : t("apply")}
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
