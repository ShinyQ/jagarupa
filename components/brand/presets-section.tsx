"use client";

import { useState } from "react";

import { useTranslations } from "next-intl";

import { Button } from "@/components/ui/button";
import { ValidationMessage } from "@/components/ui/validation-message";
import {
  type BrandProfile,
  type KitLinks,
  STYLE_PRESET_IDS,
  type StylePresetId,
} from "@/lib/actions/brand/brand.types";

import type { KitEditor } from "./kit-types";
import { PresetCard } from "./preset-card";

const MIN_PRESETS = 4;
const MAX_PRESETS = 6;

/** Selected style presets (4 to 6, one default), editable in the draft (FR-020, FR-033). */
export function PresetsSection({
  profile,
  links,
  editor,
}: {
  profile: BrandProfile;
  links: KitLinks;
  editor?: KitEditor;
}) {
  const t = useTranslations("brand.presets");
  const tb = useTranslations("brand");
  const presets = profile.stylePresets ?? [];
  const initialSelected = presets.map((p) => p.presetId);
  const initialDefault =
    presets.find((p) => p.default)?.presetId ?? initialSelected[0] ?? "hp_jujur";
  const [editing, setEditing] = useState(false);
  const [selected, setSelected] = useState<StylePresetId[]>(initialSelected);
  const [defaultId, setDefaultId] = useState<StylePresetId>(initialDefault);
  const [saving, setSaving] = useState(false);

  if (!editing) {
    return (
      <div className="flex flex-col gap-3">
        <ul className="grid grid-cols-2 gap-x-3 gap-y-4 sm:grid-cols-3 lg:grid-cols-6">
          {presets.map((preset) => (
            <PresetCard
              key={preset.presetId}
              presetId={preset.presetId}
              preview={links[`preview.${preset.presetId}`]}
              selected
              isDefault={preset.default}
            />
          ))}
        </ul>
        {editor ? (
          <Button
            type="button"
            variant="outline"
            className="self-start"
            disabled={editor.pending}
            onClick={() => {
              setSelected(initialSelected);
              setDefaultId(initialDefault);
              setEditing(true);
            }}
          >
            {t("edit")}
          </Button>
        ) : null}
      </div>
    );
  }

  const tooFew = selected.length < MIN_PRESETS;
  const tooMany = selected.length > MAX_PRESETS;

  function toggle(id: StylePresetId) {
    setSelected((current) => {
      const next = current.includes(id) ? current.filter((p) => p !== id) : [...current, id];
      if (!next.includes(defaultId) && next.length > 0) setDefaultId(next[0]);
      return next;
    });
  }

  async function save() {
    if (!editor || tooFew || tooMany) return;
    setSaving(true);
    const ok = await editor.patch({ presets: { selected, defaultPresetId: defaultId } });
    setSaving(false);
    if (ok) setEditing(false);
  }

  return (
    <div className="flex flex-col gap-3">
      <p className="text-body text-neutral-fg2">{t("hint")}</p>
      <p className="text-caption font-semibold text-neutral-fg2 tabular-nums" aria-live="polite">
        {t("count", { count: selected.length })}
      </p>
      <ul className="grid grid-cols-2 gap-x-3 gap-y-4 sm:grid-cols-3 lg:grid-cols-4">
        {STYLE_PRESET_IDS.map((id) => (
          <PresetCard
            key={id}
            presetId={id}
            preview={links[`preview.${id}`]}
            selected={selected.includes(id)}
            isDefault={selected.includes(id) && defaultId === id}
            editable
            disabled={saving}
            onToggle={() => toggle(id)}
            onMakeDefault={() => setDefaultId(id)}
          />
        ))}
      </ul>
      {tooFew ? <ValidationMessage message={t("min")} /> : null}
      {tooMany ? <ValidationMessage message={t("max")} /> : null}
      <div className="flex flex-wrap gap-2">
        <Button
          type="button"
          variant="primary"
          size="lg"
          className="min-h-11"
          disabled={tooFew || tooMany || saving || editor?.pending}
          onClick={save}
        >
          {saving ? tb("saving") : tb("save")}
        </Button>
        <Button
          type="button"
          variant="outline"
          size="lg"
          className="min-h-11"
          onClick={() => setEditing(false)}
        >
          {tb("cancel")}
        </Button>
      </div>
    </div>
  );
}
