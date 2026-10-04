// Phase 2 design token rename for spec 017 (US7, T072). Normative source:
// specs/017-jagarupa-design-language/contracts/design-tokens.md section 4.
//
//   bun scripts/codemods/rename-tokens.ts            # dry run (same as --check)
//   bun scripts/codemods/rename-tokens.ts --check    # alias: --dry-run
//   bun scripts/codemods/rename-tokens.ts --write    # apply
//
// Scope: app/**, components/**, lib/**, e2e/** (*.ts, *.tsx, *.css, *.mjs),
// minus generated code. app/globals.css is also restructured: merge entries
// collapse into the surviving role token (self aliases and duplicates are
// dropped), remove entries lose their definitions, and stale comments are
// rewritten. Docs (docs/, specs/, .agent/docs/) are updated by hand.
//
// Exit codes: 0 when nothing is pending (or after a successful --write),
// 1 when a dry run finds pending changes, 2 on a safety failure. Safety
// failures write nothing: an unmapped Fluent-era token after mapping, a
// removed token that is still used, a merge whose phase 1 values differ, or a
// duplicate theme variable with conflicting values.
import { readdirSync, readFileSync, statSync, writeFileSync } from "node:fs";
import { extname, join, relative, sep } from "node:path";

const ROOT = join(import.meta.dirname, "..", "..");
const GLOBALS = "app/globals.css";
const SCOPES = ["app", "components", "lib", "e2e"];
const EXTENSIONS = new Set([".ts", ".tsx", ".css", ".mjs"]);
const SKIP_DIRS = new Set(["node_modules", ".next"]);
const SKIP_PREFIXES = ["lib/api-client/generated/"];

// Token boundaries. A token starts after anything that cannot be part of a
// class or property name (whitespace, quote, `:` of a variant, `(`, `.`, `!`)
// and ends before anything that would extend the name. `-` followed by `-`
// is allowed at the end so `--text-large-title--line-height` still matches.
const START = "(?<![A-Za-z0-9_-])";
const END = "(?![A-Za-z0-9_]|-[A-Za-z0-9_])";

const COLOR_PREFIXES = [
  "bg",
  "text",
  "border-[xytrblse]",
  "border",
  "ring-offset",
  "inset-ring",
  "ring",
  "outline",
  "fill",
  "stroke",
  "divide",
  "placeholder",
  "decoration",
  "from",
  "via",
  "to",
  "caret",
  "accent",
  "inset-shadow",
  "drop-shadow",
  "shadow",
].join("|");

type NameRule = { from: string; to: string };

// Longest names first. `from` is a regex source with at most one group,
// referenced as $1 in `to`.
const COLOR_RULES: NameRule[] = [
  { from: "neutral-stroke1", to: "input" }, // merge
  { from: "neutral-stroke2", to: "line" },
  { from: "neutral-bg1", to: "surface" },
  { from: "neutral-bg2", to: "canvas" }, // merge
  { from: "neutral-bg3", to: "sand" },
  { from: "neutral-bg4", to: "sand-hover" },
  { from: "neutral-bg5", to: "sand-pressed" },
  { from: "neutral-bg6", to: "sand-strong" },
  { from: "neutral-fg1", to: "foreground" }, // merge
  { from: "neutral-fg2", to: "ink-2" },
  { from: "neutral-fg3", to: "muted-foreground" }, // merge
  { from: "subtle-selected", to: "state-selected" },
  { from: "subtle-pressed", to: "state-pressed" },
  { from: "subtle-hover", to: "state-hover" },
  { from: "brand-subtle-foreground", to: "clay-subtle-foreground" },
  { from: "brand-subtle", to: "clay-subtle" },
  { from: "brand-foreground", to: "clay-text" },
  { from: "brand-green-(\\d{2,3})", to: "teal-$1" },
  { from: "brand-(\\d{2,3})", to: "clay-$1" },
  { from: "tone-brand-([a-z]+)", to: "tone-clay-$1" },
  { from: "tone-green-([a-z]+)", to: "tone-olive-$1" },
  { from: "tone-orange-([a-z]+)", to: "tone-amber-$1" },
  { from: "tone-purple-([a-z]+)", to: "tone-blue-$1" },
  { from: "tone-red-([a-z]+)", to: "tone-crimson-$1" },
  {
    from: "nav-(section-fg|hover-bg|pressed-bg|active-bg|active-fg|active-bar|badge-bg|badge-fg|border|icon|bg|fg)",
    to: "rail-$1",
  },
  { from: "login-panel-([a-z]+)", to: "panel-$1" },
];

const EASE_RULES: NameRule[] = [
  { from: "fluent-decelerate", to: "jr-out" },
  { from: "fluent-accelerate", to: "jr-in" },
  { from: "fluent", to: "jr" },
];

const TEXT_RULES: NameRule[] = [{ from: "large-title", to: "display" }];

const VAR_ONLY_RULES: NameRule[] = [
  { from: "focus-stroke-inner", to: "focus-inner" },
  { from: "focus-stroke-outer", to: "focus-outer" },
];

// `focus-ring-inverse` already exists with the white outline the contract
// asks for, so usages move to it and the `focus-ring-appbar` block is dropped.
const UTILITY_RULES: NameRule[] = [
  { from: "focus-ring-appbar", to: "focus-ring-inverse" },
];

// Remove entries: definitions deleted from app/globals.css. A remaining usage
// fails the run through the leftover check.
const REMOVED_UTILITIES = [
  "acrylic",
  "glass",
  "hover-lift",
  "brand-glow",
  "cta-sheen",
  "focus-gradient-border",
  "bg-brand-gradient-soft",
  "bg-brand-gradient",
  "text-brand-gradient",
  "nav-pill-surface",
  "nav-pill",
  "focus-ring-appbar",
];
const REMOVED_KEYFRAMES = ["nav-pill-in"];
const REMOVED_VAR =
  /^(?:color-)?appbar-|^curve-(?:easy-ease|decelerate-mid|accelerate-mid)$|^fluent-shadow-|^(?:shadow-)?elevation-|^glass-|^brand-gradient$|^brand-(?:from|via|to)$|^font-geist-mono$/;

// Anything left matching these after mapping is a failure.
const FORBIDDEN_NAME =
  /^(?:neutral-|subtle-|appbar-|nav-|fluent|elevation-|glass|acrylic|brand-gradient|brand-(?:from|via|to)$|login-panel-|large-title|curve-(?:easy-ease|decelerate-mid|accelerate-mid)|geist-mono|focus-stroke-|brand-subtle|brand-foreground|brand-green-|brand-\d|tone-(?:brand|green|orange|purple|red)-)/;
const FORBIDDEN_STANDALONE = [...REMOVED_UTILITIES, "large-title"];
const VAR_NAMESPACE =
  /^(?:color-|text-|inset-shadow-|drop-shadow-|shadow-|ease-|font-|animate-)/;

// Merge entries whose phase 1 values must match (old name, surviving name).
const MERGE_PAIRS: [string, string][] = [
  ["neutral-bg2", "canvas"],
  ["neutral-fg1", "foreground"],
  ["neutral-fg3", "muted-foreground"],
  ["neutral-stroke1", "input"],
];

// Stale comments in app/globals.css, rewritten before renaming. Missing
// entries are reported as notes, never as failures.
const COMMENT_REWRITES: [string, string][] = [
  [
    "Expressed through Tailwind v4 theme variables. Token names are still the\n  inherited Fluent-era names (values remapped); a mechanical codemod renames\n  them later. See .agent/docs/brand-guidelines.md and DESIGN.md.",
    "Expressed through Tailwind v4 theme variables named by role (renamed from\n  the Fluent-era names by scripts/codemods/rename-tokens.ts). See\n  .agent/docs/brand-guidelines.md and DESIGN.md.",
  ],
  [
    "/* Semantic surface tokens (shadcn names, mapped onto Fluent neutrals). */",
    "/* Semantic surface tokens (shadcn names, mapped onto the role tokens). */",
  ],
  [
    "/* Brand foreground (links, brand text) and subtle brand tint (selected). */",
    "/* Clay text (links, brand text) and clay tint (selected). */",
  ],
  [
    "/* Fluent neutral ramp. bg1 = cards, bg2/bg3 = canvas, bg4..bg6 = wells. */",
    "/* Neutral roles: surface = cards, canvas = page, sand* = wells, ink-2 =\n     strong secondary text, line = dividers. */",
  ],
  [
    "/* Subtle (transparent) control states: hover, pressed, selected. */",
    "/* Control state fills: hover, pressed, selected. */",
  ],
  [
    "/* App shell (Azure portal style): solid brand app bar, blue-tinted\n     NavDrawer, cool canvas. Values are full colors in :root / .dark. */",
    "/* App shell: canvas hover, espresso rail and clay login panel. Values are\n     full colors in :root / .dark. */",
  ],
  [
    "/* Clay ramp (JagaRupa primary, Terakota v2). brand-* is the legacy alias\n     of clay until the token-rename codemod lands. */",
    "/* Clay ramp (JagaRupa primary, Terakota v2). */",
  ],
  [
    "/* Teal ramp (secondary, positive). brand-green-* is its legacy alias. */",
    "/* Teal ramp (secondary, positive). */",
  ],
  [
    "/* Espresso ink and sand neutrals (fixed, theme independent). Use for color\n     blocks that stay dark or warm in both themes (rail, verdict, login). */",
    "/* Espresso and crimson (fixed, theme independent). Use for color blocks\n     that look the same in both themes (rail, verdict, login). */",
  ],
  [
    "/* Status (Fluent MessageBar / Badge tint: background, foreground, border). */",
    "/* Status tints: background, foreground, border. */",
  ],
  [
    "/* KPI / accent tones (Fluent data-viz): tinted bg, text/icon fg, solid accent. */",
    "/* KPI / accent tones: tinted bg, text/icon fg, solid accent. */",
  ],
  [
    "/* Compatibility aliases: display = large title, title = title2,\n     heading = title3. */",
    "/* Compatibility aliases: title = title2, heading = title3. */",
  ],
  [
    "/* Flat design: every elevation token is `none` (kept so markup compiles). */",
    "/* Flat design: every shadow token is `none` (kept so markup compiles). */",
  ],
  [
    "/* JagaRupa curve (ease-jr). ease-fluent* are legacy aliases until the\n     token-rename codemod lands. */",
    "/* JagaRupa curves: ease-jr (standard), ease-jr-out (enter), ease-jr-in\n     (exit). */",
  ],
  [
    "/* DEPRECATED: legacy names, mapped to Fluent curves. */",
    "/* DEPRECATED: legacy curve names. */",
  ],
  [
    "Hex comments give the\n    Fluent source value.",
    "Hex comments give the\n    design source value.",
  ],
  ["    /* Fluent neutrals. */", "    /* Neutral roles. */"],
  [
    "    /* Fluent strokeFocus2 (inner, dark) and strokeFocus1 (outer, light). */",
    "    /* Focus outline (inner) and its contrasting gap (outer). */",
  ],
  [
    "    /* App shell (full colors, not HSL triplets). The app bar uses brand-600\n       because white on #037EC5 is 4.38:1, just under AA for 16px text. */",
    "    /* App shell (full colors, not HSL triplets). */",
  ],
  [
    "    /* 1px strokes and (DEPRECATED) glass surfaces as full colors. */",
    "    /* 1px strokes as full colors. */",
  ],
];

const UTILITY_DOC = `/*
  Design-system utilities (Tailwind v4 @utility, so they work with variants).

  Surfaces
    hairline                 1px line stroke on all sides.
    hairline-t / hairline-b  1px line stroke top / bottom.
    border-hairline          Color-only token (pairs with \`border\`, \`divide-*\`).
  Focus
    focus-ring               2px clay outline (2px offset) on :focus-visible.
    focus-ring-brand         Alias of focus-ring (kept name).
    focus-ring-inverse       White 2px outline on clay, teal and crimson blocks.
  Motion
    animate-enter            150-200ms fade + 4px slide up (decelerate).
    animate-fade-in / -out   Opacity fade.
    animate-drawer-in-right / animate-drawer-out-right  Drawer slide.
    stagger                  Children enter in sequence (30ms steps).
    shimmer                  Soft opacity pulse for streaming/status text.
    skeleton-shimmer         Subtle skeleton wave (give it a size).
  Misc
    metric                   Tabular numerals for KPIs.
    scrollbar-thin           Thin neutral scrollbar on a scroll container.
    scrollbar-none           Hide the scrollbar but keep scrolling.

  All motion is disabled under prefers-reduced-motion (see the end of file).
*/`;

class CodemodError extends Error {}

type Edit = { css: string; count: number };

function escapeRe(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

type Replacer = { re: RegExp; to: string };

function compile(rules: NameRule[], context: string): Replacer[] {
  return rules.map((rule) => ({
    re: new RegExp(`${START}(${context})(?:${rule.from})${END}`, "g"),
    to: rule.to,
  }));
}

const REPLACERS: Replacer[] = [
  ...compile(COLOR_RULES, `(?:${COLOR_PREFIXES})-`),
  ...compile(COLOR_RULES, "--(?:color-)?"),
  ...compile(EASE_RULES, "ease-|--ease-"),
  ...compile(TEXT_RULES, "text-|--text-"),
  ...compile(VAR_ONLY_RULES, "--"),
  ...compile(UTILITY_RULES, ""),
];

function applyRenames(text: string): { text: string; count: number } {
  let count = 0;
  let out = text;
  for (const { re, to } of REPLACERS) {
    out = out.replace(re, (match: string, prefix: string, group: unknown) => {
      const next =
        prefix + to.replace("$1", typeof group === "string" ? group : "");
      if (next !== match) count += 1;
      return next;
    });
  }
  return { text: out, count };
}

// The tailwind-merge config lists the type ramp as bare strings; `large-title`
// becomes `display`, which is usually listed already.
function fixTypeRampLists(text: string): { text: string; count: number } {
  if (!/["']large-title["']/.test(text)) return { text, count: 0 };
  let count = 0;
  const hasDisplay = /["']display["']/.test(text);
  const out = text.replace(
    /^([ \t]*)(["'])large-title\2(,?)[ \t]*\n/gm,
    (_m: string, indent: string, quote: string, comma: string) => {
      count += 1;
      return hasDisplay ? "" : `${indent}${quote}display${quote}${comma}\n`;
    },
  );
  return { text: out, count };
}

// ---------------------------------------------------------------------------
// CSS helpers. Positions are found on a comment-masked copy (comments become
// spaces, offsets unchanged) and applied to the original text.

function maskComments(css: string): string {
  return css.replace(/\/\*[\s\S]*?\*\//g, (m) => m.replace(/[^\n]/g, " "));
}

function matchingBrace(masked: string, open: number): number {
  let depth = 0;
  for (let i = open; i < masked.length; i += 1) {
    if (masked[i] === "{") depth += 1;
    else if (masked[i] === "}") {
      depth -= 1;
      if (depth === 0) return i;
    }
  }
  throw new CodemodError(`unbalanced braces after offset ${open}`);
}

function lineStart(text: string, index: number): number {
  return text.lastIndexOf("\n", index - 1) + 1;
}

function lineEndInclusive(text: string, index: number): number {
  const nl = text.indexOf("\n", index);
  return nl === -1 ? text.length : nl + 1;
}

// Start of a comment that directly heads `start` (no blank line between).
function attachedCommentStart(css: string, start: number): number {
  const trimmed = css.slice(0, start).replace(/[ \t]*\n?[ \t]*$/, "");
  if (!trimmed.endsWith("*/")) return start;
  const open = trimmed.lastIndexOf("/*");
  if (open === -1) return start;
  const ls = lineStart(css, open);
  return css.slice(ls, open).trim() === "" ? ls : start;
}

function tidyBlankLines(css: string): string {
  return css
    .replace(/\n[ \t]*\n([ \t]*\n)+/g, "\n\n")
    .replace(/\{[ \t]*\n[ \t]*\n/g, "{\n")
    .replace(/\n[ \t]*\n([ \t]*\})/g, "\n$1");
}

function removeAtBlocks(
  css: string,
  keyword: string,
  names: string[],
  onlyIfUnused: boolean,
): Edit {
  let count = 0;
  let out = css;
  for (const name of names) {
    const re = new RegExp(
      `(^|\\n)[ \\t]*@${keyword}[ \\t]+${escapeRe(name)}[ \\t]*\\{`,
    );
    for (;;) {
      const masked = maskComments(out);
      const m = re.exec(masked);
      if (!m) break;
      if (onlyIfUnused) {
        const uses =
          masked.match(new RegExp(`${START}${escapeRe(name)}${END}`, "g")) ??
          [];
        if (uses.length > 1) break;
      }
      const at = m.index + m[1].length;
      const close = matchingBrace(masked, masked.indexOf("{", at));
      out =
        out.slice(0, attachedCommentStart(out, at)) +
        out.slice(lineEndInclusive(out, close));
      count += 1;
    }
  }
  return { css: out, count };
}

type Prelude = { end: number; parts: [number, number][] };

// Comma separated selector lists (at-rule preludes excluded).
function selectorLists(masked: string): Prelude[] {
  const lists: Prelude[] = [];
  const re = /[^{};]+\{/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(masked)) !== null) {
    const start = m.index;
    const end = m.index + m[0].length - 1;
    const body = masked.slice(start, end);
    if (!body.includes(",") || body.trim().startsWith("@")) continue;
    const parts: [number, number][] = [];
    let from = start;
    for (let i = start; i <= end; i += 1) {
      if (i === end || masked[i] === ",") {
        let a = from;
        let b = i;
        while (a < b && /\s/.test(masked[a])) a += 1;
        while (b > a && /\s/.test(masked[b - 1])) b -= 1;
        parts.push([a, b]);
        from = i + 1;
      }
    }
    lists.push({ end, parts });
  }
  return lists;
}

function rewriteSelectorLists(
  css: string,
  keep: (selector: string, seen: Set<string>) => boolean,
): Edit {
  const masked = maskComments(css);
  const edits: [number, number, string][] = [];
  let count = 0;
  for (const list of selectorLists(masked)) {
    const seen = new Set<string>();
    const kept: [number, number][] = [];
    for (const part of list.parts) {
      const selector = masked.slice(part[0], part[1]).replace(/\s+/g, " ");
      if (keep(selector, seen)) {
        kept.push(part);
        seen.add(selector);
      }
    }
    if (kept.length === list.parts.length) continue;
    count += list.parts.length - kept.length;
    const first = list.parts[0];
    const last = list.parts[list.parts.length - 1];
    if (kept.length === 0) {
      edits.push([
        lineStart(css, first[0]),
        lineEndInclusive(css, matchingBrace(masked, list.end)),
        "",
      ]);
      continue;
    }
    const separator = css.slice(list.parts[0][1], list.parts[1][0]);
    edits.push([
      first[0],
      last[1],
      kept.map(([a, b]) => css.slice(a, b)).join(separator),
    ]);
  }
  let out = css;
  for (const [a, b, text] of edits.sort((x, y) => y[0] - x[0]))
    out = out.slice(0, a) + text + out.slice(b);
  return { css: out, count };
}

// Line based declaration removal. A comment that directly heads a group of
// declarations is dropped too when every declaration of the group goes.
function removeDeclarations(
  css: string,
  shouldRemove: (name: string) => boolean,
): Edit {
  const lines = css.split("\n");
  const out: (string | null)[] = [];
  let count = 0;
  let group: {
    comment: [number, number] | null;
    decls: number;
    removed: number;
  } = {
    comment: null,
    decls: 0,
    removed: 0,
  };
  const finish = () => {
    if (group.comment && group.decls > 0 && group.decls === group.removed) {
      for (let k = group.comment[0]; k <= group.comment[1]; k += 1)
        out[k] = null;
    }
    group = { comment: null, decls: 0, removed: 0 };
  };
  for (let i = 0; i < lines.length; i += 1) {
    const trimmed = lines[i].trim();
    if (trimmed.startsWith("/*")) {
      finish();
      const from = out.length;
      while (i < lines.length - 1 && !lines[i].includes("*/"))
        out.push(lines[i++]);
      out.push(lines[i]);
      group.comment = [from, out.length - 1];
      continue;
    }
    const decl = /^--([\w-]+)\s*:/.exec(trimmed);
    if (decl) {
      const chunk = [lines[i]];
      while (!lines[i].includes(";") && i + 1 < lines.length)
        chunk.push(lines[++i]);
      group.decls += 1;
      if (shouldRemove(decl[1])) {
        group.removed += 1;
        count += 1;
      } else {
        out.push(...chunk);
      }
      continue;
    }
    finish();
    out.push(lines[i]);
  }
  finish();
  return { css: out.filter((l): l is string => l !== null).join("\n"), count };
}

type Decl = {
  block: number;
  name: string;
  value: string;
  start: number;
  end: number;
};

function declarations(css: string): Decl[] {
  const masked = maskComments(css);
  const decls: Decl[] = [];
  const stack: number[] = [];
  const re = /[{}]|(^|\n)[ \t]*--([\w-]+)[ \t]*:([^;{}]*);/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(masked)) !== null) {
    if (m[0] === "{") stack.push(m.index);
    else if (m[0] === "}") stack.pop();
    else {
      decls.push({
        block: stack[stack.length - 1] ?? -1,
        name: m[2],
        value: m[3].replace(/\s+/g, " ").trim(),
        start: m.index + m[1].length,
        end: lineEndInclusive(css, m.index + m[0].length - 1),
      });
    }
  }
  return decls;
}

function dropRanges(css: string, ranges: [number, number][]): string {
  let out = css;
  for (const [a, b] of [...ranges].sort((x, y) => y[0] - x[0]))
    out = out.slice(0, a) + out.slice(b);
  return out;
}

const TRIPLET = /^(-?[\d.]+)(?:deg)?\s+([\d.]+)%\s+([\d.]+)%$/;

function isTriplet(value: string): boolean {
  return TRIPLET.test(value.trim());
}

// ---------------------------------------------------------------------------
// Theme resolution: light = :root blocks, dark = :root and .dark blocks, in
// source order (later blocks win, as in the cascade).

type Theme = Map<string, string>;

function themes(css: string): { light: Theme; dark: Theme } {
  const masked = maskComments(css);
  const light: Theme = new Map();
  const dark: Theme = new Map();
  const re = /([^{};]+)\{/g;
  let m: RegExpExecArray | null;
  while ((m = re.exec(masked)) !== null) {
    const selectors = m[1].split(",").map((s) => s.trim());
    const isRoot = selectors.includes(":root");
    if (!isRoot && !selectors.includes(".dark")) continue;
    const open = m.index + m[0].length - 1;
    const body = masked.slice(open + 1, matchingBrace(masked, open));
    if (body.includes("{")) continue;
    for (const d of body.matchAll(/--([\w-]+)\s*:([^;]*);/g)) {
      const value = d[2].replace(/\s+/g, " ").trim();
      if (isRoot) light.set(d[1], value);
      dark.set(d[1], value);
    }
  }
  return { light, dark };
}

function resolve(theme: Theme, value: string, depth = 0): string {
  if (depth > 12) return value;
  return value.replace(/var\(--([\w-]+)\)/g, (m: string, name: string) => {
    const next = theme.get(name);
    return next === undefined ? m : resolve(theme, next, depth + 1);
  });
}

type Rgba = [number, number, number, number];

function hslToRgb(h: number, s: number, l: number): [number, number, number] {
  const c = (1 - Math.abs(2 * l - 1)) * s;
  const hp = (((h % 360) + 360) % 360) / 60;
  const x = c * (1 - Math.abs((hp % 2) - 1));
  const table: [number, number, number][] = [
    [c, x, 0],
    [x, c, 0],
    [0, c, x],
    [0, x, c],
    [x, 0, c],
    [c, 0, x],
  ];
  const [r, g, b] = table[Math.min(5, Math.floor(hp))];
  const m = l - c / 2;
  return [(r + m) * 255, (g + m) * 255, (b + m) * 255];
}

function parseColor(raw: string): Rgba | null {
  let value = raw.trim();
  const hsl = /^hsl\((.*)\)$/.exec(value);
  if (hsl) value = hsl[1].trim();
  const t = TRIPLET.exec(value);
  if (t)
    return [
      ...hslToRgb(Number(t[1]), Number(t[2]) / 100, Number(t[3]) / 100),
      1,
    ];
  const hex = /^#([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(value);
  if (hex) {
    const h = hex[1].length === 3 ? hex[1].replace(/./g, (c) => c + c) : hex[1];
    return [
      parseInt(h.slice(0, 2), 16),
      parseInt(h.slice(2, 4), 16),
      parseInt(h.slice(4, 6), 16),
      1,
    ];
  }
  const rgb =
    /^rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+)\s*)?\)$/.exec(
      value,
    );
  if (rgb)
    return [
      Number(rgb[1]),
      Number(rgb[2]),
      Number(rgb[3]),
      rgb[4] === undefined ? 1 : Number(rgb[4]),
    ];
  return null;
}

// Equal within HSL to 8-bit rounding (the phase 1 triplets are rounded hex).
function sameColor(a: Rgba, b: Rgba): boolean {
  return (
    [0, 1, 2].every((i) => Math.abs(a[i] - b[i]) <= 2) &&
    Math.abs(a[3] - b[3]) <= 0.01
  );
}

function checkMerges(css: string, failures: string[]): void {
  const { light, dark } = themes(css);
  for (const [oldName, newName] of MERGE_PAIRS) {
    if (!light.has(oldName)) continue;
    for (const [label, theme] of [
      ["light", light],
      ["dark", dark],
    ] as const) {
      const a = resolve(theme, `var(--${oldName})`);
      const b = resolve(theme, `var(--${newName})`);
      const ca = parseColor(a);
      const cb = parseColor(b);
      if (!ca || !cb || !sameColor(ca, cb)) {
        failures.push(
          `merge --${oldName} -> --${newName} (${label}): values differ (${a} vs ${b})`,
        );
      }
    }
  }
}

// Variables that resolve to a full color (not an HSL triplet) in both themes.
function fullColorVars(css: string): Set<string> {
  const { light, dark } = themes(css);
  const full = new Set<string>();
  for (const name of new Set([...light.keys(), ...dark.keys()])) {
    const values = [light, dark].map((t) => resolve(t, `var(--${name})`));
    if (values.every((v) => !isTriplet(v) && parseColor(v) !== null))
      full.add(name);
  }
  return full;
}

// `hsl(var(--x))` around a variable that now holds a full color (the
// neutral-bg2 triplet merged into the full color canvas).
function unwrapFullColors(
  text: string,
  full: Set<string>,
  failures: string[],
  file: string,
): { text: string; count: number } {
  let count = 0;
  const out = text.replace(
    /hsl\(var\(--([\w-]+)\)([\s_]*\/[\s_]*([^)]*))?\)/g,
    (
      m: string,
      name: string,
      alpha: string | undefined,
      amount: string | undefined,
    ) => {
      if (!full.has(name)) return m;
      count += 1;
      if (!alpha) return `var(--${name})`;
      const a = (amount ?? "").trim();
      const pct = /^[\d.]+%$/.test(a)
        ? a
        : /^[\d.]+$/.test(a)
          ? `${Number(a) * 100}%`
          : null;
      if (!pct) {
        failures.push(
          `${file}: cannot convert ${m} (full color with alpha ${a})`,
        );
        return m;
      }
      return m.includes("_")
        ? `color-mix(in_srgb,var(--${name})_${pct},transparent)`
        : `color-mix(in srgb, var(--${name}) ${pct}, transparent)`;
    },
  );
  return { text: out, count };
}

// Duplicates within one block. `values` pass: a merge into a full color role
// keeps the full color and drops the triplet copy. `colors` pass: a
// `--color-x` theme entry keeps the copy that references `--x`. Identical
// copies keep the first occurrence. Anything else fails in the last pass.
function dedupeDeclarations(
  css: string,
  failures: string[],
  pass: "values" | "colors",
): Edit {
  const groups = new Map<string, Decl[]>();
  for (const d of declarations(css)) {
    const key = `${d.block}:${d.name}`;
    groups.set(key, [...(groups.get(key) ?? []), d]);
  }
  const drop: [number, number][] = [];
  for (const list of groups.values()) {
    if (list.length < 2) continue;
    const name = list[0].name;
    let keep = list;
    if (pass === "values" && !name.startsWith("color-")) {
      const full = list.filter((d) => !isTriplet(d.value));
      if (full.length > 0 && full.length < list.length) keep = full;
    }
    if (pass === "colors" && name.startsWith("color-")) {
      const ref = list.filter((d) =>
        d.value.includes(`var(--${name.slice("color-".length)})`),
      );
      if (ref.length > 0) keep = ref;
    }
    const distinct = new Set(keep.map((d) => d.value));
    if (distinct.size > 1) {
      if (pass === "colors")
        failures.push(
          `duplicate --${name} with conflicting values: ${[...distinct].join(" | ")}`,
        );
      continue;
    }
    for (const d of list) if (d !== keep[0]) drop.push([d.start, d.end]);
  }
  return { css: dropRanges(css, drop), count: drop.length };
}

function removeSelfAliases(css: string): Edit {
  const drop: [number, number][] = declarations(css)
    .filter((d) => d.value === `var(--${d.name})`)
    .map((d) => [d.start, d.end]);
  return { css: dropRanges(css, drop), count: drop.length };
}

function transformGlobals(
  original: string,
  failures: string[],
  notes: string[],
): Edit {
  checkMerges(original, failures);
  let css = original;
  let count = 0;
  const apply = (edit: Edit) => {
    css = edit.css;
    count += edit.count;
  };

  for (const [from, to] of COMMENT_REWRITES) {
    if (css.includes(from)) {
      css = css.replace(from, to);
      count += 1;
    } else if (!css.includes(to)) {
      notes.push(
        `${GLOBALS}: comment not found, left as is: ${JSON.stringify(from.slice(0, 60))}`,
      );
    }
  }
  const doc = /\/\*\n {2}Design-system utilities[\s\S]*?\*\//.exec(css);
  if (doc && doc[0] !== UTILITY_DOC) {
    css = css.replace(doc[0], UTILITY_DOC);
    count += 1;
  }

  // Inline the removed curve tokens before their definitions go.
  const { light } = themes(css);
  css = css.replace(/var\(--(curve-[\w-]+)\)/g, (m: string, name: string) => {
    const value = light.get(name);
    if (value === undefined || !REMOVED_VAR.test(name)) return m;
    count += 1;
    return value;
  });

  apply(removeAtBlocks(css, "utility", REMOVED_UTILITIES, false));
  apply(removeAtBlocks(css, "keyframes", REMOVED_KEYFRAMES, true));
  const removedClass = new RegExp(
    `\\.(?:${REMOVED_UTILITIES.map(escapeRe).join("|")})${END}`,
  );
  apply(rewriteSelectorLists(css, (selector) => !removedClass.test(selector)));
  apply(removeDeclarations(css, (name) => REMOVED_VAR.test(name)));

  const renamed = applyRenames(css);
  css = renamed.text;
  count += renamed.count;

  apply(dedupeDeclarations(css, failures, "values"));
  apply(removeSelfAliases(css));
  const unwrapped = unwrapFullColors(
    css,
    fullColorVars(css),
    failures,
    GLOBALS,
  );
  css = unwrapped.text;
  count += unwrapped.count;
  apply(dedupeDeclarations(css, failures, "colors"));
  apply(rewriteSelectorLists(css, (selector, seen) => !seen.has(selector)));
  return { css: tidyBlankLines(css), count };
}

// ---------------------------------------------------------------------------
// Leftover detection. Only token contexts count: CSS custom properties,
// prefixed Tailwind utilities, and (inside string literals or CSS) the
// standalone utility names. Prose such as "Fluent" or `bottom-nav` is ignored.

const STRING_LITERAL =
  /"(?:[^"\\\n]|\\.)*"|'(?:[^'\\\n]|\\.)*'|`(?:[^`\\]|\\.)*`/g;
const VAR_NAME = new RegExp(`${START}--([a-z][\\w-]*)`, "g");
const UTILITY_NAME = new RegExp(
  `${START}(?:${COLOR_PREFIXES}|ease|font|animate)-([a-z][\\w-]*)`,
  "g",
);
const STANDALONE = new RegExp(
  `${START}(${FORBIDDEN_STANDALONE.map(escapeRe).join("|")})${END}`,
  "g",
);

function leftovers(text: string, file: string): string[] {
  const isCss = file.endsWith(".css");
  const scan = isCss ? maskComments(text) : text;
  const found = new Set<string>();
  for (const m of scan.matchAll(VAR_NAME)) {
    if (
      FORBIDDEN_NAME.test(m[1]) ||
      FORBIDDEN_NAME.test(m[1].replace(VAR_NAMESPACE, ""))
    )
      found.add(`--${m[1]}`);
  }
  for (const m of scan.matchAll(UTILITY_NAME))
    if (FORBIDDEN_NAME.test(m[1])) found.add(m[0]);
  const chunks = isCss
    ? [scan]
    : [...scan.matchAll(STRING_LITERAL)].map((m) => m[0]);
  for (const chunk of chunks)
    for (const m of chunk.matchAll(STANDALONE)) found.add(m[1]);
  return [...found].sort();
}

// ---------------------------------------------------------------------------

function walk(dir: string, files: string[]): void {
  for (const entry of readdirSync(dir)) {
    if (SKIP_DIRS.has(entry)) continue;
    const full = join(dir, entry);
    const rel = relative(ROOT, full).split(sep).join("/");
    if (SKIP_PREFIXES.some((p) => `${rel}/`.startsWith(p))) continue;
    if (statSync(full).isDirectory()) walk(full, files);
    else if (EXTENSIONS.has(extname(entry))) files.push(rel);
  }
}

function main(): number {
  const args = process.argv.slice(2);
  for (const arg of args) {
    if (!["--write", "--check", "--dry-run"].includes(arg)) {
      console.error(`rename-tokens: unknown argument ${arg}`);
      return 2;
    }
  }
  const write = args.includes("--write");

  const files: string[] = [];
  for (const scope of SCOPES) walk(join(ROOT, scope), files);
  files.sort();

  const failures: string[] = [];
  const notes: string[] = [];
  const globalsBefore = readFileSync(join(ROOT, GLOBALS), "utf8");

  // The fixed `--color-sand` (#F4EEE8 in both themes) is replaced by the
  // theme aware `sand` role (neutral-bg3); existing fixed uses must move first.
  if (/--neutral-bg3\s*:/.test(globalsBefore)) {
    const fixedSand = new RegExp(
      `${START}(?:(?:${COLOR_PREFIXES})-sand|--color-sand)${END}`,
    );
    for (const file of files) {
      if (
        file !== GLOBALS &&
        fixedSand.test(readFileSync(join(ROOT, file), "utf8"))
      ) {
        failures.push(
          `${file}: uses the fixed sand color, which becomes the theme aware sand role`,
        );
      }
    }
  }

  const globals = transformGlobals(globalsBefore, failures, notes);
  const full = fullColorVars(globals.css);
  const results: { file: string; after: string; count: number }[] = [];

  for (const file of files) {
    const before =
      file === GLOBALS ? globalsBefore : readFileSync(join(ROOT, file), "utf8");
    let after = globals.css;
    let count = globals.count;
    if (file !== GLOBALS) {
      const renamed = applyRenames(before);
      const ramp = file.endsWith(".css")
        ? { text: renamed.text, count: 0 }
        : fixTypeRampLists(renamed.text);
      const unwrapped = unwrapFullColors(ramp.text, full, failures, file);
      after = unwrapped.text;
      count = renamed.count + ramp.count + unwrapped.count;
    }
    const left = leftovers(after, file);
    if (left.length > 0)
      failures.push(
        `${file}: unmapped or removed tokens remain: ${left.join(", ")}`,
      );
    if (after !== before) results.push({ file, after, count });
  }

  for (const note of notes) console.log(`note: ${note}`);
  if (failures.length > 0) {
    console.error("rename-tokens: FAILED, nothing written.");
    for (const failure of failures) console.error(`  ${failure}`);
    return 2;
  }

  const total = results.reduce((sum, r) => sum + r.count, 0);
  for (const r of results)
    console.log(`${String(r.count).padStart(5)}  ${r.file}`);
  console.log(
    `rename-tokens: ${results.length} file(s), ${total} replacement(s) ${write ? "written" : "pending"}.`,
  );
  if (!write) return results.length > 0 ? 1 : 0;
  for (const r of results) writeFileSync(join(ROOT, r.file), r.after);
  return 0;
}

try {
  process.exit(main());
} catch (error) {
  if (error instanceof CodemodError) {
    console.error(`rename-tokens: FAILED, nothing written. ${error.message}`);
    process.exit(2);
  }
  throw error;
}
