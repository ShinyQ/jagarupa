# Brand & UI Guidelines

Last updated: 2026-09-30

> JagaRupa (feature 001) keeps every design rule below. What changed is the shell: the template admin-center navigation (Chat, Playground, Agents, Models, Analytics, Logs, Users) is gone and the only surface is the seller app under `/app` (see "Shell" and "Page patterns"). All UI copy comes from `messages/{id,en}.json`; no emoji or sparkle / AI-magic icons.

## Visual direction

The app follows **Microsoft Fluent 2**, in the style of the Microsoft 365 admin
center, Azure portal, and Azure AI Foundry portal, carrying the **MII (Mitra Integrasi
Informatika)** brand:

- Fluent surfaces with an Azure portal shell: solid brand app bar, light blue NavDrawer,
  cool canvas `#F3F6F9` with white cards (dark: `#16191D` canvas, `#292929` cards), and MII
  blue `#037EC5` as the single brand color. See "Shell surfaces" below.
- MII green `#72BE46` is used **only** for success / positive states.
- No gradients (blue to green or otherwise), glows, gradient borders, sheens, glass or acrylic.
- **Pure flat design**: no box-shadows and no backdrop blur anywhere. Separation comes only
  from solid fills and 1px borders (see "Flat surfaces" below).
- Restrained motion, Fluent type ramp, 4px / 8px radii.
- Implemented with Tailwind v4 tokens and Radix primitives in `components/ui`. Do **not** add
  `@fluentui/*` or other UI dependencies.
- Icons: `lucide-react` with `strokeWidth={1.5}`, size 16 or 20 (`h-4 w-4` / `h-5 w-5`).
- Full **light + dark** themes (see Theming).

## Token sources

- Tailwind theme: the `@theme inline` block in `app/globals.css` (Tailwind v4 has no JS config).
- CSS variables: `:root` (light), `.dark`, and a shared `:root, .dark` alias block in
  `app/globals.css`. Values are HSL triplets consumed as `hsl(var(--token))` or
  `hsl(var(--token) / alpha)`; hex comments give the Fluent source value.

## Color

### Brand ramp

`brand-50` .. `brand-950` around MII blue (`brand-500`):

| 50        | 100       | 200       | 300       | 400       | 500       | 600       | 700       | 800       | 900       | 950       |
| --------- | --------- | --------- | --------- | --------- | --------- | --------- | --------- | --------- | --------- | --------- |
| `#EBF5FC` | `#D2E9F7` | `#A6D2EF` | `#6DB6E4` | `#3399D6` | `#037EC5` | `#036FAE` | `#035E94` | `#034C78` | `#033A5C` | `#022640` |

`brand-green-50` .. `brand-green-900` (MII green `#72BE46` = 500) stays available for
success accents only.

Brand semantic tokens:

| Token                            | Light                 | Dark                  | Use                              |
| -------------------------------- | --------------------- | --------------------- | -------------------------------- |
| `--primary` (`bg-primary`)       | `#037EC5`, white text | `#3399D6`, dark text  | Primary button fill, brand icons |
| `--primary-hover` / `-pressed`   | `#036FAE` / `#035E94` | `#6DB6E4` / `#037EC5` | Primary button states            |
| `--brand-foreground`             | `#036FAE`             | `#6DB6E4`             | Links, brand text (AA)           |
| `--brand-subtle` / `-foreground` | `#EBF5FC` / `#035E94` | `#033A5C` / `#A6D2EF` | Selected / brand tinted chips    |

### Neutrals

| Token                             | Light                     | Dark                         | Mapped to                                          |
| --------------------------------- | ------------------------- | ---------------------------- | -------------------------------------------------- |
| `--neutral-bg1`                   | `#FFFFFF`                 | `#292929`                    | `--card`, `--popover`                              |
| `--neutral-bg2`                   | `#FAFAFA`                 | `#1F1F1F`                    | `--background` (non-shell pages)                   |
| `--neutral-bg3`                   | `#F5F5F5`                 | `#141414`                    | `--muted`, `--secondary`                           |
| `--neutral-bg4..bg6`              | `#F0F0F0` .. `#E6E6E6`    | `#0A0A0A`, `#000`, `#333333` | Wells, stencils                                    |
| `--neutral-stroke1`               | `#D1D1D1`                 | `#525252`                    | `--input`, `--hairline-strong`                     |
| `--neutral-stroke2`               | `#E0E0E0`                 | `#3D3D3D`                    | `--border`, `--hairline`                           |
| `--neutral-fg1`                   | `#242424`                 | `#FFFFFF`                    | `--foreground`                                     |
| `--neutral-fg2`                   | `#424242`                 | `#D6D6D6`                    | Secondary emphasis                                 |
| `--neutral-fg3`                   | `#616161`                 | `#ADADAD`                    | `--muted-foreground`                               |
| `--subtle-hover/pressed/selected` | `#F5F5F5/#E0E0E0/#EBEBEB` | `#383838/#2E2E2E/#333333`    | Subtle / transparent controls (`--accent` = hover) |

Tailwind colors: `bg-neutral-bg1..6`, `border-neutral-stroke1|2`, `text-neutral-fg1..3`,
`bg-subtle-hover|pressed|selected`, plus the shadcn names (`background`, `card`, `muted`,
`border`, `foreground`, `muted-foreground`, ...).

### Status

Fills / text: `success` (`#107C10`), `warning` (`#BC4B09` text-safe; strong `#F7630C`),
`destructive` (`#C50F1F`), `info` (= brand), each with a `-foreground` pair. Dark mode
lightens them (`#54B054`, `#FAA06B`, `#DC626D`, `#3399D6`) with dark foregrounds.

Fluent MessageBar / Badge tints (`bg-status-*-bg`, `text-status-*-fg`, `border-status-*-border`):

| Status  | Background (light / dark) | Foreground (light / dark) | Border (light / dark) | Extra                                                                |
| ------- | ------------------------- | ------------------------- | --------------------- | -------------------------------------------------------------------- |
| success | `#F1FAF1` / `#052505`     | `#107C10` / `#54B054`     | `#9FD89F` / `#107C10` |                                                                      |
| warning | `#FFF9F5` / `#411200`     | `#BC4B09` / `#FAA06B`     | `#FDCFB4` / `#F7630C` | `status-warning-strong` `#F7630C`, `status-warning-accent` `#FFB900` |
| danger  | `#FDF3F4` / `#3B0509`     | `#B10E1C` / `#DC626D`     | `#EEACB2` / `#D13438` | `status-danger-strong` `#C50F1F` / `#D13438`                         |
| info    | `#EBF5FC` / `#022640`     | `#035E94` / `#6DB6E4`     | `#A6D2EF` / `#035E94` |                                                                      |

### Shell surfaces (Azure portal color pass)

Solid brand app bar, blue-tinted NavDrawer and a cool canvas behind white cards. Tokens are
full colors (not HSL triplets) declared in `:root` / `.dark` and mapped in `@theme inline`,
so use them directly as Tailwind utilities (`bg-appbar-bg`, `text-nav-active-fg`, ...).
Contrast ratios are measured against the token's own surface.

| Token                         | Light                   | Dark                     | Use / contrast                                |
| ----------------------------- | ----------------------- | ------------------------ | --------------------------------------------- |
| `--canvas`                    | `#F3F6F9`               | `#16191D`                | Page canvas behind cards (`bg-canvas`)        |
| `--canvas-hover`              | `#E6EBF0`               | `#262B31`                | Subtle hover on the canvas (breadcrumbs)      |
| `--appbar-bg`                 | `#036FAE` (brand-600)   | `#034C78` (brand-800)    | App bar; white text 5.40:1 / 9.10:1           |
| `--appbar-fg`                 | `#FFFFFF`               | `#FFFFFF`                | Product name, icons, waffle                   |
| `--appbar-hover`              | `rgba(255,255,255,0.1)` | `rgba(255,255,255,0.1)`  | White text 4.51:1 / 7.01:1                    |
| `--appbar-pressed`            | `rgba(0,0,0,0.15)`      | `rgba(0,0,0,0.2)`        | White text 6.92:1 / 11.41:1                   |
| `--appbar-focus`              | `#FFFFFF`               | `#FFFFFF`                | `focus-ring-appbar` outline (2px, offset 2px) |
| `--appbar-logo-bg`            | `#FFFFFF`               | `#FFFFFF`                | Tile behind the blue MII logo                 |
| `--appbar-search-bg`          | `#FFFFFF`               | `#022640` (brand-950)    | Search box fill                               |
| `--appbar-search-hover-bg`    | `#F3F8FC`               | `#03304F`                | Search box hover                              |
| `--appbar-search-fg`          | `#242424`               | `#FFFFFF`                | 15.52:1 / 15.51:1                             |
| `--appbar-search-placeholder` | `#616161`               | `#C3D6E4`                | 6.19:1 / 10.38:1                              |
| `--appbar-search-border`      | `#FFFFFF`               | `rgba(255,255,255,0.45)` | Dark border 3.09:1 against the bar            |
| `--appbar-badge-bg` / `-fg`   | `#FFFFFF` / `#035E94`   | `#FFFFFF` / `#034C78`    | Notification count 6.92:1 / 9.10:1            |
| `--appbar-avatar-bg` / `-fg`  | `#D2E9F7` / `#035E94`   | `#A6D2EF` / `#022640`    | App bar avatar initials 5.52:1 / 9.67:1       |
| `--nav-bg`                    | `#EFF6FC`               | `#1B2330`                | NavDrawer surface (desktop + mobile)          |
| `--nav-fg`                    | `#242424`               | `#E6EDF3`                | Item text 14.24:1 / 13.37:1                   |
| `--nav-icon`                  | `#4F6272`               | `#ADB8C4`                | Inactive icons, version 5.80:1 / 7.84:1       |
| `--nav-section-fg`            | `#3A6A8F`               | `#8FB3D1`                | Section headers 5.29:1 / 7.17:1               |
| `--nav-border`                | `#D5E3EE`               | `#2A3442`                | Drawer edge, rail dividers                    |
| `--nav-hover-bg`              | `#DCEBF7`               | `#263041`                | Item hover (text 12.77:1 / 11.24:1)           |
| `--nav-pressed-bg`            | `#C9E1F2`               | `#2D394B`                | Item pressed                                  |
| `--nav-active-bg`             | `#D2E9F7` (brand-100)   | `rgba(3,126,197,0.22)`   | Selected item (`nav-pill-surface`)            |
| `--nav-active-fg`             | `#035E94` (brand-700)   | `#6DB6E4` (brand-300)    | Selected text/icon 5.52:1 / 5.57:1            |
| `--nav-active-bar`            | `#037EC5` (brand-500)   | `#3399D6` (brand-400)    | 4px `nav-pill` bar 3.49:1 / 3.92:1            |
| `--nav-badge-bg` / `-fg`      | `#FFFFFF` / `#035E94`   | `#033A5C` / `#A6D2EF`    | Nav count badge 6.92:1 / 7.42:1               |

Notes:

- The light app bar is brand-600, not brand-500: white on `#037EC5` is 4.38:1, just under
  AA for the 16px product name.
- App bar controls use `focus-ring-appbar` (white 2px outline with a 2px gap), not
  `focus-ring`. Flyouts opened from the bar keep normal `bg-popover` surfaces.
- Pressed states darken instead of lightening so text stays AA while pressed.

### Charts

Fluent data-viz palette starting with brand, `hsl(var(--chart-1..8))`
(`bg-chart-N` / `text-chart-N`):

| 1 brand   | 2 cornflower | 3 berry   | 4 teal    | 5 lavender | 6 light green | 7 blue    | 8 pumpkin |
| --------- | ------------ | --------- | --------- | ---------- | ------------- | --------- | --------- |
| `#037EC5` | `#637CEF`    | `#E3008C` | `#2AA0A4` | `#9373C0`  | `#13A10E`     | `#3A96DD` | `#CA5010` |

Dark mode uses lightened variants. `--chart-grid` (stroke2) and `--chart-axis` (fg3) color
gridlines and ticks. **Charts must read these tokens**, never hardcoded colors. Minimal
chrome: no axis lines, light gridlines, no gradient fills.

## Typography

- UI: `font-sans` = `"Segoe UI Variable", "Segoe UI", -apple-system, BlinkMacSystemFont,
"Helvetica Neue", sans-serif`. No web font is loaded for UI text.
- Mono: `font-mono` = `"Cascadia Code", Consolas, var(--font-geist-mono), monospace`.
  Geist Mono is the only `next/font/google` font (`app/layout.tsx`, `--font-geist-mono`).
- Fluent type ramp (normal tracking, no negative letter-spacing):

  | Class              | Size / line height | Weight  |
  | ------------------ | ------------------ | ------- |
  | `text-caption`     | 12 / 16px          | inherit |
  | `text-body`        | 14 / 20px          | inherit |
  | `text-subtitle`    | 16 / 22px          | 600     |
  | `text-title3`      | 20 / 28px          | 600     |
  | `text-title2`      | 24 / 32px          | 600     |
  | `text-title1`      | 28 / 36px          | 600     |
  | `text-large-title` | 40 / 52px          | 600     |

- Compatibility aliases: `text-display` = large title, `text-title` = title2,
  `text-heading` = title3. Micro sizes `text-2xs` (10/14, Fluent caption2) and `text-xs-sm`.
- Body text defaults to `text-body` (14/20). Page titles use `text-title2`.
- Metrics use the `metric` utility (tabular numerals).

## Shape and elevation

- Radius: `rounded-sm` / `rounded-md` = 4px (controls, inputs, buttons, badges);
  `rounded-lg` / `rounded-xl` (and `rounded-2xl`) = 8px (cards, dialogs, drawers).
  `--radius` = `0.5rem`.
- **No shadows.** Every `--fluent-shadow-*`, `--shadow-*` (Tailwind defaults included) and
  `--elevation-*` token resolves to `none`, and blur tokens resolve to `0`. The utilities
  (`shadow-2|4|8|16|28|64`, `shadow-elevation-1|2|3`) still compile but render nothing; do not
  add new usages.

## Flat surfaces

| Surface / state       | Treatment                                                                       |
| --------------------- | ------------------------------------------------------------------------------- |
| Cards, KPI tiles      | Solid `bg-card` + 1px `border-border`                                           |
| Floating overlays (1) | Solid `bg-popover` / `bg-card` + 1px `border-border-strong`                     |
| Modal backdrop        | Solid `bg-scrim` (`--scrim`: black/40 light, black/60 dark), no blur            |
| Hover                 | Fill change: `bg-subtle-hover`, or `bg-brand-subtle` for brand-tinted items     |
| Pressed               | Darker fill: `bg-subtle-pressed`, `bg-primary-pressed`                          |
| Selected              | Brand fill (`bg-brand-subtle`, `bg-primary`) or brand border (`border-primary`) |
| Focus                 | `focus-ring` outline (never a box-shadow)                                       |

- (1) Menus, popovers, select, tooltips, toasts, dialogs, drawers and the command palette.
- `--border-strong` = `#C7CED6` light / `#4A4F57` dark (Tailwind `border-border-strong`).
- `acrylic` and `glass` are kept as names but render a solid `--neutral-bg1` surface.
- `hover-lift` is a fill + strong-stroke change on hover (no lift, no shadow).

## Controls

- Heights: 32px default, 24px small, 40px large.
- Buttons: `primary` (brand fill), `default` (neutral outline, `bg-card` + stroke1),
  `subtle` (transparent, `subtle-hover` / `subtle-pressed`), `transparent` (text only),
  plus `destructive` where needed.
- Buttons are flat fills: hover changes the fill, `active:` uses the darker pressed fill.
- Inputs: 4px radius, 1px `border-input`, brand border (`border-primary`) on focus, plus the
  keyboard focus ring.
- Focus: `focus-ring` (alias `focus-ring-brand`) draws a 2px `outline` in
  `--focus-stroke-inner` (black in light / white in dark) with a 1px offset on
  `:focus-visible`. It uses `outline`, not box-shadow, so it survives the flat pass. `--ring` =
  the inner stroke, so shadcn `ring-ring` matches.

## Motion

- Durations: `--duration-ultra-fast` 50ms, `--duration-faster` 100ms, `--duration-fast`
  150ms, `--duration-normal` 200ms, `--duration-slow` 300ms.
- Curves: `--curve-easy-ease` `cubic-bezier(0.33,0,0.67,1)`, `--curve-decelerate-mid`
  `cubic-bezier(0.1,0.9,0.2,1)` (entry), `--curve-accelerate-mid`
  `cubic-bezier(0.9,0.1,1,0.2)` (exit). Tailwind: `ease-fluent`, `ease-fluent-decelerate`,
  `ease-fluent-accelerate`.
- Animations: `animate-fade-in` (200ms), `animate-fade-out` (150ms), `animate-enter`
  (200ms fade + 4px slide, decelerate), `animate-drawer-in-right` (300ms decelerate),
  `animate-drawer-out-right` (200ms accelerate), accordion / collapsible.
- A global `prefers-reduced-motion` block collapses all animation and transitions.

## Theming (light + dark)

- Theme is resolved **server-side** in `app/layout.tsx` from the `theme` cookie so the
  `.dark` class is present in the initial HTML (no flash, no inline script). **Light is the
  default**; dark applies only when `theme === 'dark'`. The toggle in
  `components/layout/theme-toggle.tsx` (seller header and Account page) persists the choice via
  `persistTheme()` (cookie + `localStorage`).
- Alias tokens are declared on `:root, .dark` so they resolve per theme wherever `.dark` sits.

## Shell

Seller surface frame (`components/layout/app-shell.tsx`), mobile first, usable on desktop:

- **Top app bar** (`components/seller/seller-header.tsx`): solid brand `bg-appbar-bg` with white
  content: brand mark + product name, active shop (tenant) name, a demo badge for demo sessions,
  the Ctrl/Cmd+K command palette trigger (md and wider; palette lazy loaded from
  `components/layout/command-palette.tsx`), language toggle and theme toggle.
- **Bottom nav** (`components/seller/bottom-nav.tsx`, below `md`): at most 5 destinations from
  `lib/nav/seller-menu.ts` (today Beranda, Proses, Akun), 24px icons, labels always visible,
  safe-area padding.
- **Side nav** (`components/layout/sidebar.tsx`, `md` and wider): `bg-nav-bg` with the same
  `SELLER_MENU`. The selected item gets a 4px wide x 16-20px tall rounded brand bar at its left
  (`nav-pill`) and a brand-tinted selected background (`nav-pill-surface` /
  `bg-nav-active-bg`) with `text-nav-active-fg`.
- A skip link to `#main-content`; touch targets at least 44px.
- **Pages**: `PageContainer` + `PageHeader` (title `text-title2`), one primary action per screen.

## Page patterns (seller surface)

- **Home**: credit balance card, self-test launcher, recent runs list.
- **Run detail**: status badge plus a live timeline from the run event stream, with a cancel
  action while the run is open.
- **Settings / Account**: plain forms and list rows (Fluent cards with 1px borders).
- **Tables** (Fluent DataGrid via `components/data/data-table-shell.tsx` +
  `pagination-bar.tsx`) and **KPI tiles** (`components/ui/stat-card.tsx`) remain the mandated
  building blocks when a screen needs them.
- **Details** open in right-side panels / drawers (Fluent OverlayDrawer,
  `animate-drawer-in-right`, solid surface + `border-border-strong`).
- **MessageBar** banners (status tint tokens) for info, warning, and demo read-only mode.
- **Charts** (`components/charts/`): Fluent palette, minimal chrome, `sr-only` data fallback.
- **Login**: Microsoft sign-in card look: centered 440px card, logo top-left inside the card,
  Entra ID and demo options, language toggle.
- Consistent empty / loading / error states (`components/ui/state-shell.tsx`), skeletons via
  `skeleton-shimmer`. Verify light + dark, mobile widths, and long text.

### Example: brand health page composition (feature 013)

`/app/health` ("Kesehatan Brand") is the reference for a data-heavy seller page built only from
the mandated blocks, mobile first and usable on desktop:

1. `PageContainer` + `PageHeader` (title, period summary, an export action for CSV, Excel
   and PDF, a link that opens the metric definitions sheet).
2. Filter bar (`components/health/filter-bar.tsx`): period presets 7 / 30 / 90 days plus a custom
   range, brand, channel and engine as `filter-dropdown` / `filter-chips`. Filters live in the
   address so a view can be shared and reloaded; on phones the bar scrolls horizontally, it never
   wraps into a second toolbar.
3. Summary row of `stat-card` tiles (one column on phones, two from `sm`, four from `lg`):
   first-pass rate, final pass rate, "X dari Y aset lolos", cost per asset in IDR, money saved
   estimate. Vary tones; `green` only for pass-style metrics, `red` only for failures.
4. Sections wrapped in `components/health/section-frame.tsx` (`bg-card`, 1px `border-border`,
   8px radius, `SectionHeader`, own loading skeleton and `state-shell` error, so one slow section
   never blanks the page): quality trend and slop bands (`components/charts/` via `charts/lazy.tsx`,
   `--chart-*` tokens, reference lines at 60 and 75, `sr-only` table fallback), refusals and
   safety, cost and credits, latency, engines, eval tile.
5. Rules table (`data-table-shell` + `pagination-bar`); a row opens
   `/app/health/rules/[ruleId]` with the occurrences table, whose run, asset and audit ids link
   only to pages of the same tenant.
6. Small samples show `components/health/small-n-hint.tsx` (neutral `message-bar` tint, never
   a warning color); estimates carry an "estimasi" `badge`; the demo session shows the read-only
   `message-bar`.

The operator page `/ops/health` uses the same frame and blocks with aggregates only, a budget
`progress-bar` (brand fill; status tints at the 50 / 80 / 100% thresholds) and a plain link to the
workbook. No shadows, gradients or sparkle icons anywhere; verify light, dark and 360px widths.

## Design-system utilities

Defined with Tailwind v4 `@utility` in `app/globals.css` (variants work). The comment block
above them is the source of truth.

| Utility                                | Purpose                                                       |
| -------------------------------------- | ------------------------------------------------------------- |
| `hairline`, `hairline-t`, `hairline-b` | 1px neutral stroke; `border-hairline` is the color-only token |
| `acrylic`                              | Solid `--neutral-bg1` surface (flat; name kept, no blur)      |
| `focus-ring`, `focus-ring-brand`       | Fluent 2px outline focus ring on `:focus-visible`             |
| `nav-pill`                             | Solid brand NavDrawer selection indicator bar                 |
| `nav-pill-surface`                     | Neutral selected nav item background                          |
| `stagger`                              | Children enter in 30ms steps (first 8 by `nth-child`)         |
| `shimmer`                              | Soft opacity pulse for streaming / status text                |
| `skeleton-shimmer`                     | Subtle Fluent skeleton wave                                   |
| `metric`                               | Tabular numerals                                              |
| `scrollbar-thin`, `scrollbar-none`     | Thin neutral scrollbar / hidden scrollbar                     |

**Deprecated** (kept so existing markup does not break; remove usages):

| Utility                                                  | Now degrades to                                                 |
| -------------------------------------------------------- | --------------------------------------------------------------- |
| `bg-brand-gradient`                                      | Solid brand fill                                                |
| `bg-brand-gradient-soft`                                 | Subtle brand tint (`--brand-subtle`)                            |
| `text-brand-gradient`                                    | Brand foreground text color                                     |
| `brand-glow`                                             | No-op (`position: relative` only)                               |
| `cta-sheen`                                              | No-op (`position: relative` only)                               |
| `glass`                                                  | Same as `acrylic` (solid surface)                               |
| `hover-lift`                                             | Fill + `border-strong` change on hover, no shadow or translate  |
| `focus-gradient-border`                                  | Stroke1 border, brand border on focus, outline ring on keyboard |
| `ease-out-expo`, `ease-spring`                           | Mapped to Fluent decelerate / easy-ease curves                  |
| `--brand-from/-via/-to`, `--brand-gradient`, `--glass-*` | Solid brand / neutral values                                    |

Global scrollbar (thin, neutral) and `::selection` (brand tint) live in the base layer.

## Component API quick reference (v1.0.0)

- **Button**: `default`/`primary` (brand fill), `outline`/`secondary` (Fluent neutral default), `ghost`/`subtle`,
  `transparent`, `destructive`, `link`. Sizes `xs`/`sm` 24px, `default` 32px, `lg` 40px, `icon-sm`/`icon`/`icon-lg`.
- **Badge**: `appearance` (`filled | tint | outline | ghost`), `color` (`brand | success | warning | danger | informative | neutral | subtle | teal | purple | orange`),
  `shape` (`rounded | circular | square`). Legacy `variant` names still map.
- **Card**: `CardHeader action` + `CardAction` for the "View all" link. **Table**: `TableHead sortable/sortDirection/onSort`,
  `TableRow selected`, `TableSelectionCell`, 44px rows.
- **DataTableShell**: `title`, `description`, `toolbar`, `actions`, `search`, `headerActions`, `footer`. Without a `toolbar`, search and
  actions sit on the title row.
- **New primitives**: `drawer.tsx` (`Drawer`/`OverlayDrawer`, `DrawerContent side/size`, `DrawerHeader`, `DrawerTitle` required,
  `DrawerBody`, `DrawerFooter`), `message-bar.tsx` (`MessageBar intent/title/actions/onDismiss/layout`), `toolbar.tsx`
  (`Toolbar`, `ToolbarButton icon/appearance/pressed/iconOnlyBelow`, `ToolbarDivider`, `ToolbarGroup`, `ToolbarSpacer`),
  `link.tsx` (`Link`/`TextLink`), `persona.tsx` (`Persona`), `state-shell.tsx`.
- **Layout**: `PageHeader` (`title`, `description`, `commandBar`, `actions`, `breadcrumbs` auto from pathname, `size`, `icon`, `meta`,
  `divider`), `PageContainer` (`size`, default `full`; `animate`), `SectionHeader` (`linkHref`, `linkLabel`, `size`).
  App bar is 48px (`h-[calc(100dvh-3rem)]` for full-height pages). NavDrawer collapses to a 48px rail (Cmd/Ctrl+B).
- **Demo sessions**: read `useDashboard().user?.demo` and show an info `MessageBar` on pages with mutations.

## Brand assets

- Logo: `public/images/mii.png` (blue/green "M" mark + wordmark). Render it on a white
  surface on any blue or dark background so it stays legible (the app bar puts it on a
  white `bg-appbar-logo-bg` tile). Used in `components/layout/topbar.tsx` and
  `app/(public)/login/page.tsx`.
- Favicons / PWA: `public/images/mii.png` via `metadata.icons` in `app/layout.tsx`;
  `public/site.webmanifest` with `theme_color #037EC5`.
- App name: `APP_CONFIG.name` in `lib/config/constants.ts` (default "MII Template Dashboard",
  overridable via `NEXT_PUBLIC_APP_NAME`).

## Sign-in page

- Split screen at `lg`+ (55/45): a solid `bg-login-panel-bg` brand panel (`#036FAE` light, `#013352` dark; white text,
  `--login-panel-muted` for secondary copy) with logo + `APP_CONFIG.name`, headline, three feature rows in
  `bg-login-panel-badge` icon squares, a static KPI preview card (flat, 1px border, xl+), faint concentric-ring line art
  (`--login-panel-stroke`) and a "Powered by" + version footer. Below `lg` it collapses to a compact brand strip.
- Form panel on `bg-canvas`, max 400px: Microsoft button (primary, only when Entra is configured), email form, demo button
  with a read-only badge (only when `DEMO_LOGIN_ENABLED`), error `MessageBar`, footer with `ThemeToggle appearance="subtle"`.
- Motion: `motion-safe:animate-login-enter` (280ms, 8px rise, decelerate) with staggered feature rows.

## Reusable patterns (mandated building blocks)

- **`components/ui/stat-card.tsx`**: KPI tile for every summary row. `tone` is `brand | green | teal | orange | purple | red`
  (Fluent data-viz, tokens `--tone-{t}-bg|fg|accent`): tinted icon badge plus a 3px top accent. Vary tones across a row;
  use `red` only for errors/failures and `green` for success-style metrics.
- **`components/data/data-table-shell.tsx`** + **`pagination-bar.tsx`**: the table standard.
- **`components/charts/`**: theme-aware Recharts wrappers, lazy-loaded via `charts/lazy.tsx`.
- **`components/layout/command-palette.tsx`**: Cmd+K wayfinding over the RBAC-filtered nav.
- `PageContainer` / `PageHeader` / `SectionHeader` for page rhythm.

## UI rules

1. Reuse existing primitives in `components/ui/*` before creating variants.
2. Use tokens (`primary`, `neutral-*`, `status-*`, `chart-*`), never raw hex in components.
3. No gradients, glows, gradient borders, glass, acrylic, box-shadows or backdrop blur. Flat fills and 1px borders only.
4. Keep contrast accessible (WCAG AA) in both light and dark themes.
5. Preserve responsive behavior for the mobile nav drawer.
