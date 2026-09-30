import localFont from "next/font/local";

/**
 * Brand kit whitelist fonts (004 catalogs.md, OFL 1.1, vendored under
 * `public/fonts`). Only brand screens import this module; with `preload: false`
 * a font file downloads only when a kit card renders text in that family.
 */

const plusJakartaSans = localFont({
  src: [
    { path: "../../public/fonts/plus-jakarta-sans/plus-jakarta-sans-400.woff2", weight: "400", style: "normal" },
    { path: "../../public/fonts/plus-jakarta-sans/plus-jakarta-sans-500.woff2", weight: "500", style: "normal" },
    { path: "../../public/fonts/plus-jakarta-sans/plus-jakarta-sans-700.woff2", weight: "700", style: "normal" },
    { path: "../../public/fonts/plus-jakarta-sans/plus-jakarta-sans-800.woff2", weight: "800", style: "normal" },
  ],
  display: "swap",
  preload: false,
  fallback: ["sans-serif"],
});

const poppins = localFont({
  src: [
    { path: "../../public/fonts/poppins/poppins-400.woff2", weight: "400", style: "normal" },
    { path: "../../public/fonts/poppins/poppins-600.woff2", weight: "600", style: "normal" },
    { path: "../../public/fonts/poppins/poppins-700.woff2", weight: "700", style: "normal" },
  ],
  display: "swap",
  preload: false,
  fallback: ["sans-serif"],
});

const inter = localFont({
  src: [
    { path: "../../public/fonts/inter/inter-400.woff2", weight: "400", style: "normal" },
    { path: "../../public/fonts/inter/inter-600.woff2", weight: "600", style: "normal" },
  ],
  display: "swap",
  preload: false,
  fallback: ["sans-serif"],
});

const nunito = localFont({
  src: [
    { path: "../../public/fonts/nunito/nunito-400.woff2", weight: "400", style: "normal" },
    { path: "../../public/fonts/nunito/nunito-600.woff2", weight: "600", style: "normal" },
    { path: "../../public/fonts/nunito/nunito-700.woff2", weight: "700", style: "normal" },
  ],
  display: "swap",
  preload: false,
  fallback: ["sans-serif"],
});

const montserrat = localFont({
  src: [
    { path: "../../public/fonts/montserrat/montserrat-400.woff2", weight: "400", style: "normal" },
    { path: "../../public/fonts/montserrat/montserrat-600.woff2", weight: "600", style: "normal" },
    { path: "../../public/fonts/montserrat/montserrat-700.woff2", weight: "700", style: "normal" },
  ],
  display: "swap",
  preload: false,
  fallback: ["sans-serif"],
});

const baloo2 = localFont({
  src: [
    { path: "../../public/fonts/baloo-2/baloo-2-600.woff2", weight: "600", style: "normal" },
    { path: "../../public/fonts/baloo-2/baloo-2-700.woff2", weight: "700", style: "normal" },
    { path: "../../public/fonts/baloo-2/baloo-2-800.woff2", weight: "800", style: "normal" },
  ],
  display: "swap",
  preload: false,
  fallback: ["sans-serif"],
});

const lora = localFont({
  src: [
    { path: "../../public/fonts/lora/lora-400.woff2", weight: "400", style: "normal" },
    { path: "../../public/fonts/lora/lora-600.woff2", weight: "600", style: "normal" },
  ],
  display: "swap",
  preload: false,
  fallback: ["serif"],
});

const playfairDisplay = localFont({
  src: [
    { path: "../../public/fonts/playfair-display/playfair-display-600.woff2", weight: "600", style: "normal" },
    { path: "../../public/fonts/playfair-display/playfair-display-700.woff2", weight: "700", style: "normal" },
  ],
  display: "swap",
  preload: false,
  fallback: ["serif"],
});

const dmSerifDisplay = localFont({
  src: [
    { path: "../../public/fonts/dm-serif-display/dm-serif-display-400.woff2", weight: "400", style: "normal" },
  ],
  display: "swap",
  preload: false,
  fallback: ["serif"],
});

const caveat = localFont({
  src: [
    { path: "../../public/fonts/caveat/caveat-600.woff2", weight: "600", style: "normal" },
    { path: "../../public/fonts/caveat/caveat-700.woff2", weight: "700", style: "normal" },
  ],
  display: "swap",
  preload: false,
  fallback: ["cursive"],
});

export const BRAND_FONT_FAMILIES = [
  "Plus Jakarta Sans",
  "Poppins",
  "Inter",
  "Nunito",
  "Montserrat",
  "Baloo 2",
  "Lora",
  "Playfair Display",
  "DM Serif Display",
  "Caveat",
] as const;

export type BrandFontFamily = (typeof BRAND_FONT_FAMILIES)[number];

const FONTS: Record<BrandFontFamily, { className: string; style: { fontFamily: string } }> = {
  "Plus Jakarta Sans": plusJakartaSans,
  "Poppins": poppins,
  "Inter": inter,
  "Nunito": nunito,
  "Montserrat": montserrat,
  "Baloo 2": baloo2,
  "Lora": lora,
  "Playfair Display": playfairDisplay,
  "DM Serif Display": dmSerifDisplay,
  "Caveat": caveat,
};

export function isBrandFontFamily(value: unknown): value is BrandFontFamily {
  return (
    typeof value === "string" &&
    (BRAND_FONT_FAMILIES as readonly string[]).includes(value)
  );
}

/**
 * className and inline style for a whitelist family at a weight. Unknown
 * families fall back to the UI font so a stale kit never breaks the card.
 */
export function brandFont(
  family: string,
  weight?: number,
): { className?: string; style: { fontFamily?: string; fontWeight?: number } } {
  if (!isBrandFontFamily(family)) return { style: { fontWeight: weight } };
  const font = FONTS[family];
  return {
    className: font.className,
    style: { fontFamily: font.style.fontFamily, fontWeight: weight },
  };
}
