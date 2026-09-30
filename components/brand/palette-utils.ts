import type { PaletteColor } from "@/lib/actions/brand/brand.types";
import { relativeLuminance } from "@/lib/brand/contrast";

const FALLBACK_DARK = "#1F1F1F";
const FALLBACK_LIGHT = "#FFFFFF";

function byLuminance(colors: PaletteColor[]) {
  return colors
    .map((c) => ({ c, l: relativeLuminance(c.hex) ?? 0.5 }))
    .sort((a, b) => a.l - b.l);
}

/** Darkest and lightest kit colors (the derived neutrals), for previews and contrast. */
export function paletteExtremes(colors: PaletteColor[] | undefined): {
  dark: { hex: string; name: string };
  light: { hex: string; name: string };
} {
  const sorted = byLuminance(colors ?? []);
  const dark = sorted[0];
  const light = sorted[sorted.length - 1];
  return {
    dark:
      dark && dark.l < 0.2
        ? { hex: dark.c.hex, name: dark.c.nameId }
        : { hex: FALLBACK_DARK, name: FALLBACK_DARK },
    light:
      light && light.l > 0.7
        ? { hex: light.c.hex, name: light.c.nameId }
        : { hex: FALLBACK_LIGHT, name: FALLBACK_LIGHT },
  };
}
