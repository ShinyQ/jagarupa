"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";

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
import { RadioGroup } from "@/components/ui/radio";
import { TextArea } from "@/components/ui/textarea";
import {
  type BrandProfile,
  type KitDraftPatch,
  type Register,
  REGISTERS,
  SAPAAN,
  type Sapaan,
} from "@/lib/actions/brand/brand.types";

import type { KitEditor } from "./kit-types";

const EMOJI_OPTIONS = ["0", "1", "2", "3"];

/** Edit register, sapaan, emoji budget, principles, tagline and voice samples (FR-033). */
export default function ToneEditSheet({
  profile,
  editor,
  onClose,
}: {
  profile: BrandProfile;
  editor: KitEditor;
  onClose: () => void;
}) {
  const t = useTranslations("brand.tone");
  const tb = useTranslations("brand");
  const tone = profile.tone;
  const [register, setRegister] = useState<Register>(tone.register);
  const [sapaan, setSapaan] = useState<Sapaan>(tone.sapaan);
  const [emojiMax, setEmojiMax] = useState(String(tone.emojiMax));
  const [principles, setPrinciples] = useState<string[]>(
    (tone.principles ?? []).map((p) => p.id),
  );
  const [tagline, setTagline] = useState(profile.tagline?.id ?? "");
  const [voice, setVoice] = useState((tone.voiceSamples ?? []).join("\n"));
  const [saving, setSaving] = useState(false);

  const voiceSamples = voice
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
  const principlesValid =
    principles.length === 3 && principles.every((p) => p.trim().length > 0);
  const valid = principlesValid && voiceSamples.length <= 10;

  async function save() {
    const patch: KitDraftPatch = {};
    const toneEdit: NonNullable<KitDraftPatch["tone"]> = {};
    if (register !== tone.register) toneEdit.register = register;
    if (sapaan !== tone.sapaan) toneEdit.sapaan = sapaan;
    if (Number(emojiMax) !== tone.emojiMax) toneEdit.emojiMax = Number(emojiMax);
    const trimmed = principles.map((p) => p.trim());
    if (trimmed.join("\n") !== (tone.principles ?? []).map((p) => p.id).join("\n")) {
      toneEdit.principles = trimmed;
    }
    if (voiceSamples.join("\n") !== (tone.voiceSamples ?? []).join("\n")) {
      toneEdit.voiceSamples = voiceSamples;
    }
    if (Object.keys(toneEdit).length > 0) patch.tone = toneEdit;
    if (tagline.trim() !== (profile.tagline?.id ?? "")) patch.tagline = { id: tagline.trim() };
    if (Object.keys(patch).length === 0) {
      onClose();
      return;
    }
    setSaving(true);
    const ok = await editor.patch(patch);
    setSaving(false);
    if (ok) onClose();
  }

  return (
    <Drawer open onOpenChange={(open) => (open ? undefined : onClose())}>
      <DrawerContent size="md">
        <DrawerHeader>
          <DrawerTitle>{t("editTitle")}</DrawerTitle>
          <DrawerDescription>{t("editDescription")}</DrawerDescription>
        </DrawerHeader>
        <DrawerBody className="flex flex-col gap-5">
          <div className="flex flex-col gap-1">
            <label htmlFor="kit-tagline" className="text-body font-semibold text-neutral-fg1">
              {t("tagline")}
            </label>
            <Input
              id="kit-tagline"
              value={tagline}
              maxLength={60}
              onChange={(e) => setTagline(e.target.value)}
              className="h-11"
            />
          </div>
          <fieldset>
            <legend className="text-body font-semibold text-neutral-fg1">{t("register")}</legend>
            <RadioGroup
              name="kit-register"
              className="mt-2"
              value={register}
              onChange={(value) => setRegister(value as Register)}
              options={REGISTERS.map((id) => ({
                value: id,
                label: `${tb(`register.${id}.label`)}: ${tb(`register.${id}.description`)}`,
              }))}
            />
          </fieldset>
          <fieldset>
            <legend className="text-body font-semibold text-neutral-fg1">
              {tb("sapaan.label")}
            </legend>
            <RadioGroup
              name="kit-sapaan"
              orientation="horizontal"
              className="mt-2"
              value={sapaan}
              onChange={(value) => setSapaan(value as Sapaan)}
              options={SAPAAN.map((id) => ({ value: id, label: tb(`sapaan.${id}`) }))}
            />
          </fieldset>
          <fieldset>
            <legend className="text-body font-semibold text-neutral-fg1">{t("emojiLabel")}</legend>
            <RadioGroup
              name="kit-emoji"
              orientation="horizontal"
              className="mt-2"
              value={emojiMax}
              onChange={setEmojiMax}
              options={EMOJI_OPTIONS.map((value) => ({ value, label: value }))}
            />
          </fieldset>
          <fieldset className="flex flex-col gap-2">
            <legend className="text-body font-semibold text-neutral-fg1">{t("principles")}</legend>
            {[0, 1, 2].map((i) => (
              <Input
                key={i}
                aria-label={t("principle", { n: i + 1 })}
                value={principles[i] ?? ""}
                maxLength={40}
                onChange={(e) =>
                  setPrinciples((current) => {
                    const next = [...current];
                    next[i] = e.target.value;
                    return next;
                  })
                }
                className="h-11"
              />
            ))}
          </fieldset>
          <div className="flex flex-col gap-1">
            <label htmlFor="kit-voice" className="text-body font-semibold text-neutral-fg1">
              {t("voiceSamples")}
            </label>
            <TextArea
              id="kit-voice"
              rows={5}
              value={voice}
              onChange={(e) => setVoice(e.target.value)}
              aria-describedby="kit-voice-hint"
            />
            <p id="kit-voice-hint" className="text-caption text-neutral-fg2">
              {t("voiceSamplesHint")}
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
