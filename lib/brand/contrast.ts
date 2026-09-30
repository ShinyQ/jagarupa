/** WCAG 2.x contrast (FR-014, FR-032), mirrored client-side for instant feedback. */

export const AA_NORMAL_TEXT = 4.5;

export function parseHex(hex: string): [number, number, number] | null {
  const match = /^#?([0-9a-f]{6})$/i.exec(hex.trim());
  if (!match) return null;
  const n = Number.parseInt(match[1], 16);
  return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
}

function channel(value: number): number {
  const c = value / 255;
  return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
}

export function relativeLuminance(hex: string): number | null {
  const rgb = parseHex(hex);
  if (!rgb) return null;
  const [r, g, b] = rgb.map(channel);
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

/** Contrast ratio between two hex colors (1 to 21), or null for invalid input. */
export function contrastRatio(a: string, b: string): number | null {
  const la = relativeLuminance(a);
  const lb = relativeLuminance(b);
  if (la === null || lb === null) return null;
  const [hi, lo] = la >= lb ? [la, lb] : [lb, la];
  return (hi + 0.05) / (lo + 0.05);
}

/** Rounded down to one decimal so 4.49 never displays as a passing 4.5. */
export function formatRatio(ratio: number): string {
  return (Math.floor(ratio * 10) / 10).toFixed(1);
}

export function passesAA(ratio: number | null): boolean {
  return ratio !== null && ratio >= AA_NORMAL_TEXT;
}

/** Best text color (from the given list) on a background, by contrast. */
export function bestTextOn(background: string, candidates: string[]): {
  hex: string;
  ratio: number;
} | null {
  let best: { hex: string; ratio: number } | null = null;
  for (const hex of candidates) {
    const ratio = contrastRatio(hex, background);
    if (ratio !== null && (!best || ratio > best.ratio)) best = { hex, ratio };
  }
  return best;
}
