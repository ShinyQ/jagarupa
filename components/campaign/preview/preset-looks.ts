/*
  Client copy of the style preset grade recipes for the Studio preview
  (017 B4). Keep in sync with services/api/config/brand/style_presets.yaml
  (`presets[].id` and `presets[].lut`); the backdrop art per id lives in
  ./backdrops.tsx. Never fetched at runtime: the preview is a rough,
  free approximation of the look, not the real LUT.
*/

export type PresetGrade = {
  temperatureK: number;
  tint: number;
  saturation: number;
  contrast: number;
  blackLift: number;
  grainSigma: number;
};

export type PresetLook = {
  grade: PresetGrade;
  /** Top-down presets (flat lay) get a small round contact shadow. */
  topDown?: boolean;
};

const NEUTRAL: PresetGrade = {
  temperatureK: 0,
  tint: 0,
  saturation: 1,
  contrast: 1,
  blackLift: 0.02,
  grainSigma: 1.5,
};

export const PRESET_LOOKS: Record<string, PresetLook> = {
  pagi_di_warung: {
    grade: { temperatureK: 300, tint: 0, saturation: 0.95, contrast: 1.0, blackLift: 0.02, grainSigma: 2.5 },
  },
  flatlay_pasar: {
    grade: { temperatureK: 0, tint: 0, saturation: 0.9, contrast: 1.0, blackLift: 0.02, grainSigma: 2.0 },
    topDown: true,
  },
  teras_golden_hour: {
    grade: { temperatureK: 500, tint: 2, saturation: 1.0, contrast: 0.95, blackLift: 0.04, grainSigma: 2.0 },
  },
  hp_jujur: {
    grade: { temperatureK: 0, tint: 0, saturation: 1.0, contrast: 1.0, blackLift: 0.02, grainSigma: 3.5 },
  },
  kertas_polos: {
    grade: { temperatureK: 100, tint: 0, saturation: 1.0, contrast: 1.0, blackLift: 0.02, grainSigma: 1.5 },
  },
  etalase_toko: {
    grade: { temperatureK: -100, tint: 0, saturation: 0.95, contrast: 1.05, blackLift: 0.01, grainSigma: 1.5 },
  },
  kain_batik_alas: {
    grade: { temperatureK: 200, tint: 0, saturation: 0.95, contrast: 1.0, blackLift: 0.02, grainSigma: 2.0 },
  },
};

export function presetLook(presetId: string): PresetLook {
  return PRESET_LOOKS[presetId] ?? { grade: NEUTRAL };
}

/** Grain overlay only for presets with visible noise (grainSigma >= 3). */
export function hasGrain(grade: PresetGrade): boolean {
  return grade.grainSigma >= 3;
}

/**
 * CSS filter approximating a LUT recipe: warm temperature as a little sepia,
 * cool as a small hue shift, saturation, contrast, and black lift as a
 * slightly lower contrast with a touch more brightness.
 */
export function gradeFilter(grade: PresetGrade): string {
  const parts: string[] = [];
  const warmth = grade.temperatureK / 1000;
  if (warmth > 0) parts.push(`sepia(${(warmth * 0.4).toFixed(3)})`);
  if (warmth < 0) parts.push(`hue-rotate(${(warmth * -40).toFixed(1)}deg)`);
  if (grade.tint) parts.push(`hue-rotate(${(grade.tint * -0.75).toFixed(1)}deg)`);
  parts.push(`saturate(${grade.saturation.toFixed(3)})`);
  parts.push(`contrast(${(grade.contrast * (1 - grade.blackLift * 2)).toFixed(3)})`);
  parts.push(`brightness(${(1 + grade.blackLift).toFixed(3)})`);
  return parts.join(" ");
}

/** "W:H" channel ratio as a number (width / height); 1 when unreadable. */
export function ratioValue(ratio: string): number {
  const [w, h] = ratio.split(":").map(Number);
  return w > 0 && h > 0 ? w / h : 1;
}
