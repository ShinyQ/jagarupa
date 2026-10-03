# UI Contract: Design Tokens and Rename Map

Normative for `017-jagarupa-design-language`. Phase 1 (US1 foundation) sets the values in `app/globals.css` under the **current** names; phase 2 (US7) renames the names with `scripts/codemods/rename-tokens.ts` using section 4. Values come from `design.md` section 2 plus the contrast corrections of research R9.

## 1. Color roles

| Role (phase 2 name) | Phase 1 name(s) | Light | Dark |
|---|---|---|---|
| `surface` | `neutral-bg1`, `card`, `popover` | `#FFFFFF` | `#211B18` |
| `canvas` | `neutral-bg2`, `canvas`, `background` | `#F7F3EF` | `#171311` |
| `sand` (dark: raised) | `neutral-bg3`, `secondary`, `muted` | `#F4EEE8` | `#2B2420` |
| `sand-hover` | `neutral-bg4`, `subtle-selected` | `#EFE7DF` | `#2E2723` |
| `sand-pressed` | `neutral-bg5`, `subtle-pressed` | `#E9DFD6` | `#332B26` |
| `sand-strong` | `neutral-bg6` | `#E2D6CB` | `#3A322D` |
| `foreground` (ink, espresso) | `neutral-fg1`, `foreground` | `#1F1A17` | `#F3EBE4` |
| `ink-2` | `neutral-fg2` | `#3D3430` | `#D9CEC5` |
| `muted-foreground` | `neutral-fg3`, `muted-foreground` | `#6E625A` | `#A89A90` |
| `line` | `neutral-stroke2`, `border`, `hairline` | `#EFE6DD` | `#3A322D` |
| `line-strong` | `border-strong` | `#DCCFC4` | `#4A403A` (proposed) |
| `input` | `neutral-stroke1`, `input` | `#A08F83` | `#7A6C62` |
| `primary` (clay-500 / clay-400 dark) | `primary` | `#C8502D` | `#E57A55` |
| `primary-foreground` | `primary-foreground` | `#FFFFFF` | `#1F1A17` |
| `primary-hover` (clay-600) | `primary-hover` | `#B5451F` | `#EC9373` |
| `primary-pressed` (clay-700) | `primary-pressed` | `#9A3A1A` | `#D9693F` |
| `clay-subtle` (clay-50) | `brand-subtle` | `#FBEEE8` | `#3A2219` |
| `clay-subtle-foreground` (clay-700) | `brand-subtle-foreground` | `#9A3A1A` | `#F6B8A0` |
| `clay-text` | `brand-foreground` | `#B5451F` | `#EC9373` |
| `clay-100` | `brand-100` | `#F6D9CC` | n/a |
| `teal-500` | `success`, `brand-green-500` | `#0E7C7B` | `#3FB3B0` (text, data) |
| `teal-600` | `brand-green-600` | `#0B6968` | n/a |
| `status-success-bg` / `-fg` (teal tint / fg) | same | `#D8F1EF` / `#0A4F4D` | `#15302F` / `#7FD3CF` (proposed) |
| `status-warning-bg` / `-fg` (amber) | same | `#FDEBD9` / `#8A4A0B` | `#3A2A14` / `#F2C894` (proposed) |
| `destructive`, `status-danger-strong` (crimson) | same | `#B4232F` | `#F07A84` |
| `status-danger-bg` / `-fg` | same | `#FCEBED` / `#9C1C27` | `#3A1A1D` / `#F5A3AA` (proposed) |
| `scrim` | `scrim` | espresso 60% | black 60% |
| `rail-bg` / `rail-fg` / `rail-active-bg` / `rail-active-bar` | `nav-bg` / `nav-fg` / `nav-active-bg` / `nav-active-bar` | `#1F1A17` / `#E9DED4` / `#3A322D` / `#E57A55` | same |
| `panel-bg` / `panel-fg` | `login-panel-bg` / `login-panel-fg` | `#C8502D` / `#FFFFFF` | `#C8502D` / `#FFFFFF` |

Color blocks (home header, verdict pass and refused, login panel, Create) keep clay-500, teal-500 and crimson fills with white text in both themes. Dark values marked n/a are not used as fills in dark mode. Values marked (proposed) are not given by design.md; they are implementation choices that MUST meet section 3 and MAY be adjusted during US1.

## 2. Type, shape, motion

| Token | Value |
|---|---|
| `--font-display` | Bricolage Grotesque (variable), fallback `ui-sans-serif, system-ui` |
| `--font-sans` | Onest (variable), fallback `ui-sans-serif, system-ui` |
| `--font-mono` | JetBrains Mono (variable), fallback `ui-monospace, Menlo, Consolas` |
| `text-display` (phase 1 alias of `text-large-title`) | 40/44, display 800, -0.02em |
| `text-title1` / `title2` / `title3` | 32/36 800 / 24/28 700 / 20/26 700, display |
| `text-subtitle` | 16/22, sans 600 |
| `text-body` | 15/22 sans 400; 14/20 under `.density-compact` |
| `text-caption` | 12/16, sans 500 |
| `kpi` | 22 to 40, display 800, `tabular-nums` |
| Radius control / card / sheet | 12 px / 16 px / 20 px (top) |
| Chip, avatar | full |
| Target min / primary mobile | 44 px / 48 px |
| `ease-jr` | `cubic-bezier(0.2, 0, 0, 1)`, 150 to 200 ms |
| Step slide | 8 px translate, 200 ms, none under reduced motion |
| Shadows, elevation, blur | `none` |
| Focus | 2 px outline `primary`, 2 px offset; white (`focus-ring-inverse`) on clay, teal and crimson blocks |
| Icon stroke | 1.75 |

## 3. Contrast pairs (must hold, WCAG 2.2 AA)

| Pair | Ratio | Rule |
|---|---|---|
| White on clay-500 | 4.52 | text 4.5 |
| White on teal-500 | 5.01 | text 4.5 |
| White on crimson | 6.52 | text 4.5 |
| Espresso on white | 17.24 | text 4.5 |
| Espresso on sand | 14.97 | text 4.5 |
| Muted on white / canvas / sand | 5.90 / 5.35 / 5.13 | text 4.5 |
| Clay-700 on clay-50 | 6.18 | text 4.5 (clay-500 on clay-50 is 3.99, not allowed) |
| Teal-fg on teal-tint | 7.93 | text 4.5 |
| Amber-fg on amber-tint | 5.89 | text 4.5 |
| Input border on white | 3.11 | non-text 3.0 |
| Clay focus on white / on espresso rail | 4.52 / 3.81 | non-text 3.0 |
| Dark: ink on canvas / surface | 15.66 / 14.43 | text 4.5 |
| Dark: muted on canvas / surface | 6.76 / 6.23 | text 4.5 |
| Dark: clay-400 on canvas / espresso on clay-400 | 6.37 / 5.95 | text 4.5 |
| Dark: teal-400 on canvas / surface | 7.28 / 6.71 | text 4.5 |
| Dark: input border on surface | 3.36 | non-text 3.0 |
| Chart marks on chart surface | at least 3.0 or direct label | non-text 3.0 (amber 2.44 on white needs labels) |

## 4. Rename map (phase 2 codemod)

Applied to Tailwind color utilities with any prefix and variant (`bg-`, `text-`, `border-`, `ring-`, `outline-`, `fill-`, `stroke-`, `divide-`, `placeholder-`, `decoration-`, `from-`, `via-`, `to-`, `/alpha` suffixes) and to CSS custom properties (`--x`, `--color-x`, `var(--x)`). Order matters: longer names first.

| Old (Fluent) | New (role) | Kind |
|---|---|---|
| `neutral-bg1` | `surface` | rename |
| `neutral-bg2` | `canvas` | merge (values equal after phase 1) |
| `neutral-bg3` | `sand` | rename |
| `neutral-bg4` | `sand-hover` | rename |
| `neutral-bg5` | `sand-pressed` | rename |
| `neutral-bg6` | `sand-strong` | rename |
| `neutral-fg1` | `foreground` | merge |
| `neutral-fg2` | `ink-2` | rename |
| `neutral-fg3` | `muted-foreground` | merge |
| `neutral-stroke1` | `input` | merge |
| `neutral-stroke2` | `line` | rename |
| `subtle-hover` | `state-hover` | rename |
| `subtle-pressed` | `state-pressed` | rename |
| `subtle-selected` | `state-selected` | rename |
| `brand-subtle-foreground` | `clay-subtle-foreground` | rename |
| `brand-subtle` | `clay-subtle` | rename |
| `brand-foreground` | `clay-text` | rename |
| `brand-green-{50..900}` | `teal-{50..900}` | rename |
| `brand-{50..950}` | `clay-{50..950}` | rename |
| `tone-brand-*` | `tone-clay-*` | rename |
| `tone-green-*` | `tone-olive-*` | rename |
| `tone-orange-*` | `tone-amber-*` | rename |
| `tone-purple-*` | `tone-blue-*` | rename |
| `tone-red-*` | `tone-crimson-*` | rename |
| `nav-*` (`bg`, `fg`, `icon`, `section-fg`, `border`, `hover-bg`, `pressed-bg`, `active-bg`, `active-fg`, `active-bar`, `badge-bg`, `badge-fg`) | `rail-*` | rename |
| `login-panel-*` | `panel-*` | rename |
| `focus-ring-appbar` | `focus-ring-inverse` | rename |
| `focus-stroke-inner` / `focus-stroke-outer` | `focus-inner` / `focus-outer` | rename |
| `ease-fluent-decelerate` | `ease-jr-out` | rename |
| `ease-fluent-accelerate` | `ease-jr-in` | rename |
| `ease-fluent` | `ease-jr` | rename |
| `text-large-title` | `text-display` | rename |
| `appbar-*` | (none) | remove; must have 0 usages after US1 |
| `curve-easy-ease`, `curve-decelerate-mid`, `curve-accelerate-mid` | (none) | remove; inlined into `ease-jr*` |
| `fluent-shadow-*`, `elevation-*`, `nav-pill`, `nav-pill-surface`, `glass-*`, `glass`, `acrylic`, `hover-lift`, `brand-glow`, `cta-sheen`, `focus-gradient-border`, `bg-brand-gradient`, `bg-brand-gradient-soft`, `text-brand-gradient`, `brand-from`, `brand-via`, `brand-to`, `brand-gradient` | (none) | remove; must have 0 usages |
| `font-geist-mono` | (none) | remove; replaced by `--font-mono` in phase 1 |

Unchanged names (role-neutral already): `primary*`, `secondary*`, `accent*`, `destructive*`, `success*`, `warning*`, `info*`, `status-*`, `chart-*`, `canvas`, `canvas-hover`, `scrim`, `ring`, `border`, `border-strong`, `card*`, `popover*`, `muted*`, `hairline` utilities, the type ramp except `large-title`.

The codemod MUST fail (no writes) when any of these prefixes remain unmapped after applying the table: `neutral-`, `subtle-`, `appbar-`, `nav-` (as a color token), `fluent`, `elevation-`, `glass`, `acrylic`, `brand-gradient`, `login-panel-`, `large-title`.
