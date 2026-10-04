# JagaRupa design language (Terakota v2)

Last updated: 2026-10-03 (spec 017)

JagaRupa has its own design language, **Terakota v2**. It replaced the inherited Fluent 2 /
MII-blue template look (constitution v2.4.0, principles VII and XII). Sources of truth, in order:

1. `specs/017-jagarupa-design-language/design.md` (approved design, values and IA).
2. This guide (rules, token mapping, patterns).
3. `app/globals.css` (the implemented tokens; the comment blocks there are authoritative for
   utilities).
4. `DESIGN.md` at the repo root: the generated visual record of the shipped system (produced by
   impeccable `document` when spec 017 finishes). `PRODUCT.md` holds users, purpose and
   principles.

All UI copy comes from `messages/{en,id}.json`. No em dashes anywhere (code, comments, docs, UI).

## Principles

1. **Pure flat.** No shadows, no backdrop blur, no gradients, no glows, no glass or acrylic.
   Separation comes from solid fills and 1px lines only.
2. **Color blocking on white work surfaces.** Clay and teal own whole regions (home header block,
   moment card, verdict block, action cards, login panel, Create button). Work happens on white
   cards over a slightly warm canvas. Never scatter small terracotta accents over a cream ground.
3. **The seller's product photo is the hero.** UI chrome recedes around photos and results; no
   decorative imagery competes with them.
4. **One obvious next action per screen.** One primary (clay) button per view; everything else is
   secondary (sand), dark (espresso), subtle or a link. Three taps to a result.
5. **Operators get density.** The `/ops` console uses dense mode (body 14/20, 36px table rows,
   tabular numbers). Sellers get focus, larger targets and reassurance.

Also binding from `PRODUCT.md`: WCAG 2.2 AA in light and dark, 44px minimum touch targets, visible
keyboard focus, reduced motion respected, readable outdoors on low-end Android.

## Color

Values below are the implemented tokens in `app/globals.css`. Contrast ratios are WCAG 2.x ratios
measured against the stated surface. Light is the default theme.

### Roles (light)

| Role                                  | Hex                                                        | Use                                                                        | Contrast                                          |
| ------------------------------------- | ---------------------------------------------------------- | -------------------------------------------------------------------------- | ------------------------------------------------- |
| Clay (primary) `clay-500`             | `#C8502D`                                                  | Primary actions, Create button, home header block, login panel, brand mark | White text 4.52:1                                 |
| Clay hover `clay-600`                 | `#B5451F`                                                  | Primary hover; also brand text and links (`text-brand-foreground`)         | White text 5.47:1                                 |
| Clay pressed `clay-700`               | `#9A3A1A`                                                  | Primary pressed; text on clay tint                                         | White 7.01:1; on `#FBEEE8` 6.18:1                 |
| Clay tint `clay-50` / `clay-100`      | `#FBEEE8` / `#F6D9CC`                                      | Selected list item, avatar, subtle brand fill                              | Fill only                                         |
| Teal (secondary, positive) `teal-500` | `#0E7C7B`                                                  | Next-moment card, Guardian pass block, brand score tile, positive data     | White text 5.01:1                                 |
| Teal hover `teal-600`                 | `#0B6968`                                                  | Teal hover                                                                 | White 6.49:1                                      |
| Teal tint / teal fg                   | `#D8F1EF` (`teal-100`), `#E6F5F3` (success bg) / `#0A4F4D` | Success chips and message bars                                             | 7.93:1 on `#D8F1EF`, 8.36:1 on `#E6F5F3`          |
| Espresso (ink)                        | `#1F1A17`                                                  | Body text, dark buttons, desktop rail                                      | On white 17.24:1, on canvas 15.61:1               |
| Muted                                 | `#6E625A`                                                  | Secondary text, captions, axis labels                                      | On white 5.90:1, on canvas 5.35:1, on sand 5.13:1 |
| Surface                               | `#FFFFFF`                                                  | Cards, forms, sheets, work surfaces                                        |                                                   |
| Canvas                                | `#F7F3EF`                                                  | Page background behind cards (a slight warm grey, never cream-dominant)    |                                                   |
| Sand                                  | `#F4EEE8`                                                  | Wells, secondary buttons, chips, hover fill                                |                                                   |
| Line                                  | `#EFE6DD`                                                  | 1px card and divider borders (decorative, 1.23:1)                          |                                                   |
| Overlay stroke (`border-strong`)      | `#D4C5B8`                                                  | 1px border on menus, popovers, dialogs, drawers, toasts                    |                                                   |
| Input stroke                          | `#A08F83`                                                  | Input, select and checkbox borders                                         | 3.11:1 on white (non-text AA)                     |
| Amber tint / amber fg                 | `#FDF1E3` / `#8A4A0B`                                      | Warning, "perlu dicek" (design.md draft tint `#FDEBD9`, 5.89:1)            | 6.16:1                                            |
| Crimson (danger)                      | `#B4232F`                                                  | Errors, refusals, blocked, destructive buttons. A distinct hue from clay   | White 6.52:1                                      |
| Crimson tint / fg                     | `#FCEBED` / `#9C1C27`                                      | Danger chips and message bars                                              | 6.99:1                                            |
| Info blue                             | `#3F6E9A`                                                  | Informational fills and icons                                              | White 5.37:1                                      |
| Info tint / fg                        | `#EAF1F8` / `#2F5A82`                                      | Info chips and message bars                                                | 6.34:1                                            |
| Scrim                                 | espresso at 60% (`rgba(31,26,23,0.6)`)                     | Modal backdrop, solid, no blur                                             |                                                   |

### Roles (dark)

| Role               | Hex                                                                                                                    | Contrast                                           |
| ------------------ | ---------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------- |
| Canvas             | `#171311`                                                                                                              |                                                    |
| Surface (cards)    | `#211B18`                                                                                                              |                                                    |
| Raised / sand well | `#2B2420`                                                                                                              |                                                    |
| Line               | `#3A322D`                                                                                                              |                                                    |
| Overlay stroke     | `#4A3F38`                                                                                                              |                                                    |
| Input stroke       | `#7A6C62`                                                                                                              | 3.36:1 on surface                                  |
| Ink                | `#F3EBE4`                                                                                                              | 15.66:1 on canvas, 14.43:1 on surface              |
| Muted              | `#A89A90`                                                                                                              | 6.76:1 on canvas, 6.23:1 on surface                |
| Primary (clay-400) | `#E57A55`, espresso text on it                                                                                         | 6.37:1 on canvas; espresso text on clay-400 5.95:1 |
| Teal (teal-400)    | `#3FB3B0`                                                                                                              | 7.28:1 on canvas                                   |
| Status tints       | success `#0E2826` / `#5CC6C2`, warning `#33210C` / `#F0B25A`, danger `#3A1216` / `#F07A84`, info `#14222F` / `#8DB3D6` | 7.64:1, 8.23:1, 6.12:1, 7.35:1                     |
| Scrim              | black at 65%                                                                                                           |                                                    |

**Color blocks do not invert.** Header blocks, verdict blocks, the login panel, the Create button
and StatCard `block` tiles keep clay-500 / teal-500 / crimson / espresso fills with white text in
both themes. Only controls that sit on surfaces (primary buttons, links, focus) switch to the
lighter dark-theme values.

### Role to token mapping

Token names are still the inherited Fluent-era names with remapped values. A planned mechanical
codemod (`scripts/codemods/rename-tokens.ts`, spec 017 phase 2) renames them to role names (for
example `neutral-bg1` to `surface`, `neutral-fg2` to `muted-foreground`, `ease-fluent` to
`ease-jr`). Until then, use the current names below; new code may already use the new names that
exist today (`clay-*`, `teal-*`, `espresso*`, `sand`, `crimson`, `font-display`, `ease-jr`).

| Role                             | Current token / utility                                                                        | CSS variable                       |
| -------------------------------- | ---------------------------------------------------------------------------------------------- | ---------------------------------- |
| Surface                          | `bg-card`, `bg-popover`, `bg-neutral-bg1`                                                      | `--neutral-bg1`                    |
| Canvas                           | `bg-canvas` (body default); `bg-background` / `bg-neutral-bg2`                                 | `--canvas`, `--neutral-bg2`        |
| Sand well, secondary fill        | `bg-neutral-bg3`, `bg-muted`, `bg-secondary`; fixed `bg-sand`                                  | `--neutral-bg3`                    |
| Hover / pressed / selected fills | `bg-subtle-hover`, `bg-subtle-pressed`, `bg-subtle-selected`, `bg-neutral-bg4/5`               | `--subtle-*`                       |
| Ink                              | `text-foreground`, `text-neutral-fg1`                                                          | `--neutral-fg1`                    |
| Strong secondary text            | `text-neutral-fg2`                                                                             | `--neutral-fg2`                    |
| Muted                            | `text-muted-foreground`, `text-neutral-fg3`                                                    | `--neutral-fg3`                    |
| Line                             | `border-border`, `border-neutral-stroke2`, `hairline*`                                         | `--neutral-stroke2`                |
| Overlay stroke                   | `border-border-strong`                                                                         | `--border-strong`                  |
| Input stroke                     | `border-input`, `border-neutral-stroke1`                                                       | `--neutral-stroke1`                |
| Primary (clay)                   | `bg-primary`, `hover:bg-primary-hover`, `active:bg-primary-pressed`, `text-primary-foreground` | `--primary*`                       |
| Brand text / links               | `text-brand-foreground`                                                                        | `--brand-foreground`               |
| Clay tint (selected)             | `bg-brand-subtle`, `text-brand-subtle-foreground`                                              | `--brand-subtle*`                  |
| Clay block (fixed)               | `bg-clay-500` (legacy alias `bg-brand-500`)                                                    | `--color-clay-*`                   |
| Teal block (fixed)               | `bg-teal-500` (legacy alias `bg-brand-green-500`)                                              | `--color-teal-*`                   |
| Espresso block (fixed)           | `bg-espresso`, `bg-espresso-700/600/500`                                                       | `--color-espresso*`                |
| Danger block (fixed)             | `bg-crimson`; themed fill `bg-destructive`                                                     | `--color-crimson`, `--destructive` |
| Status tints                     | `bg-status-{success,warning,danger,info}-bg`, `text-status-*-fg`, `border-status-*-border`     | `--status-*`                       |
| Status fills                     | `bg-success`, `bg-warning`, `bg-info`, `bg-destructive` + `-foreground`                        | `--success` ...                    |
| Rail (desktop nav)               | `bg-nav-bg`, `text-nav-fg`, `bg-nav-active-bg`, `bg-nav-active-bar`                            | `--nav-*`                          |
| Header bar                       | `bg-appbar-bg`, `text-appbar-fg`, `focus-ring-appbar`                                          | `--appbar-*`                       |
| Login panel                      | `bg-login-panel-bg`, `text-login-panel-fg`                                                     | `--login-panel-*`                  |
| Modal backdrop                   | `bg-scrim`                                                                                     | `--scrim`                          |
| KPI tones                        | `bg-tone-{t}-bg`, `text-tone-{t}-fg`, `text-tone-{t}-accent`                                   | `--tone-*`                         |
| Charts                           | `chart-1..8`, `chart-grid`, `chart-axis`                                                       | `--chart-*`                        |
| Focus                            | `focus-ring` (white `focus-ring-inverse` on clay, teal or espresso blocks)                                                                                   | `--focus-stroke-inner`             |

Never put raw hex values in components. The only fixed hex values live in `globals.css`,
`components/seller/brand-mark.tsx` and `scripts/generate-icons.mjs`.

### Data viz

| 1 clay    | 2 teal    | 3 espresso-500 | 4 amber   | 5 dusty blue | 6 olive   | 7 umber   | 8 slate      |
| --------- | --------- | -------------- | --------- | ------------ | --------- | --------- | ------------ |
| `#C8502D` | `#0E7C7B` | `#5A4E46`      | `#B7791F` | `#4F7CA8`    | `#7A8B3A` | `#8C6D5A` | `#6B7A8F`    |

Dark mode uses lightened variants (`#E57A55`, `#3FB3B0`, `#BFB2A7`, `#E8B04B`, `#7FA6CC`,
`#A3B45E`, `#C4A08A`, `#6FD0CC`). Every light series reaches 3:1 on white. `--chart-grid` (line) and `--chart-axis` (muted) color
gridlines and ticks.

Semantics: **good = teal, bad = crimson, never clay for "bad"** (clay is the brand and the
primary action). Warnings use amber. Charts read the `--chart-*` tokens through the wrappers in
`components/charts/` (lazy via `charts/lazy.tsx`); minimal chrome (no axis lines, light
gridlines, no gradient fills) and an `sr-only` table fallback.

## Typography

All faces are OFL and load via `next/font/google` in `app/layout.tsx`:

- **Bricolage Grotesque** (`font-display`, `--font-bricolage`): display, page and section titles,
  KPI numbers, the wordmark. Every `text-title3` and larger renders in it automatically (base
  layer), with -0.015em tracking.
- **Onest** (`font-sans`, `--font-onest`): UI, body, forms, tables, buttons, captions.
- **JetBrains Mono** (`font-mono`, `--font-jetbrains-mono`): IDs, trace ids, hashes, code.

No serif display face. Brand-kit fonts under `public/fonts` are for generated images, not the UI.

| Class              | Size / line height               | Weight            | Face      |
| ------------------ | -------------------------------- | ----------------- | --------- |
| `text-caption`     | 12 / 16px                        | 500 by convention | Onest     |
| `text-body`        | 15 / 22px                        | 400               | Onest     |
| `text-dense`       | 14 / 20px (ops and eval only)    | 400               | Onest     |
| `text-subtitle`    | 16 / 22px                        | 600               | Onest     |
| `text-title3`      | 20 / 26px                        | 700               | Bricolage |
| `text-title2`      | 24 / 28px                        | 700               | Bricolage |
| `text-title1`      | 32 / 36px                        | 800               | Bricolage |
| `text-large-title` | 40 / 44px                        | 800               | Bricolage |

- Aliases: `text-display` = large title, `text-title` = title2, `text-heading` = title3.
- Seller UI never goes below 12px (`text-caption`), bottom nav labels included. The only
  exception is the numeric notification count (10px). Micro sizes `text-2xs` (10/14) and
  `text-xs-sm` (11/16) are legacy; ops may use them for keyboard hints and trace chips.
- Ops dense mode uses `text-dense` (never `text-[14px]`); `components/ops/dense.ts` holds the
  shared dense class strings.
- Body defaults to `text-body`; page titles use `text-title2`; hero greetings use `text-title1`.
- KPI numbers: `font-display font-extrabold metric` (tabular numerals), 22 to 40px.

## Shape

| Radius                      | Value             | Use                                                     |
| --------------------------- | ----------------- | ------------------------------------------------------- |
| `rounded-sm`                | 6px               | Checkboxes, small tags and badges                       |
| `rounded-md`                | 12px              | Controls: buttons, inputs, selects, toggles, menu items |
| `rounded-lg` / `rounded-xl` | 16px (`--radius`) | Cards, tiles, color blocks, popovers                    |
| `rounded-2xl`               | 20px              | Sheets (top corners) and dialogs                        |
| `rounded-full`              | full              | Chips, avatars, the center Create button on mobile      |

## Spacing and touch targets

- 4px base grid; card padding 16px on mobile, 20 to 24px on desktop; 12 to 16px gaps in grids.
- Touch targets at least **44px** (default button and icon button `h-11`). Primary buttons on
  mobile are **48px** (`size="lg"`), sticky actions full width.
- Bottom nav and sticky bars respect the safe-area inset.

## States

| State                        | Treatment                                                                                                                          |
| ---------------------------- | ---------------------------------------------------------------------------------------------------------------------------------- |
| Hover                        | One step darker fill (`primary-hover`, `subtle-hover`, `neutral-bg4`)                                                              |
| Pressed                      | Two steps darker (`primary-pressed`, `subtle-pressed`, `neutral-bg5`)                                                              |
| Selected (media, cards)      | 3px clay outline                                                                                                                   |
| Selected (lists, nav, chips) | Clay tint fill (`bg-brand-subtle`) + clay text                                                                                     |
| Focus                        | `focus-ring`: 2px clay outline, 2px offset, on `:focus-visible` (outline, never box-shadow); `focus-ring-appbar` on the header bar |
| Disabled                     | Sand fill with muted text at 70%                                                                                                   |
| Loading / empty / error      | `skeleton-shimmer`, `components/ui/state-shell.tsx`, `empty-state`, `error-state` with retry                                       |
| Demo read-only               | Neutral `NoticeChip` in the `PageHeader` meta row; demo writes return 403                                                          |

## Motion

- 150 to 200ms with `ease-jr` (`cubic-bezier(0.2, 0, 0, 1)`). Legacy `ease-fluent*` names are
  aliases until the codemod.
- Functional only: fades, 4 to 8px slides for step transitions and entry (`animate-enter`),
  drawers. No decorative or looping animation besides loading shimmer.
- Utilities (`app/globals.css`):

  | Utility              | Use                                                                          |
  | -------------------- | ---------------------------------------------------------------------------- |
  | `animate-enter`      | Page and card entry: 4px rise + fade (PageContainer plays it).               |
  | `animate-step-in`    | Wizard step change: 8px slide + fade, 200ms. Back: add `[--step-from:-8px]`. |
  | `stagger-in`         | On a list: children fade up in 30ms steps (first 8, the rest together).      |
  | `animate-reveal`     | Verdict or result reveal: scale 0.98 to 1 + fade, 240ms.                     |
  | `animate-check-draw` | On an svg: draws the stroke of its `.check-path` (set `pathLength={1}`).     |

- Numbers that count up (credits, scores): `useCountUp(target)` from `lib/hooks/use-count-up.ts`
  (rAF, SSR renders the final value, reduced motion skips the count).
- `prefers-reduced-motion` collapses all animation and transitions (end of `globals.css`); the
  utilities above also render their end state.

## Iconography

- `lucide-react` with **1.75 stroke** (`strokeWidth={1.75}`), 16, 18, 20 or 24px. Buttons set
  the stroke and size for nested icons.
- **No sparkles or AI-magic icons, no emoji as icons**, no illustrated mascots.
- Status icons pair with text; color is never the only signal.

## Shell and IA

### Seller (`/app`)

- **Mobile bottom nav** (`components/seller/bottom-nav.tsx`, `SELLER_MENU` in
  `lib/nav/seller-menu.ts`): Beranda / Home (`/app`), Pustaka / Library (`/app/library`),
  center **Buat / Create** (`/app/studio`, clay fill), Riwayat / History (`/app/runs`),
  Merek / Brand (`/app/brand`, also active on `/app/health/*` with shared Kit and Kesehatan tabs).
  Labels always visible.
- **Header** (`components/seller/seller-header.tsx`): slim, page title and the avatar menu on
  mobile. The **avatar menu is Akun** (`components/seller/account-menu.tsx`): account, shop
  settings, engines, rules, audit, language, theme, sign out, ops link.
- **Desktop rail** (`md` and wider): espresso rail 232px (`bg-nav-bg`), clay "Buat promo" button
  on top, then Beranda, Pustaka, Riwayat, Merek, account at the bottom. Selected item: raised
  espresso fill, white text and a clay-400 bar (`nav-pill`).
- Planner (`/app/planner`) is entered from the Beranda moment card and Studio step 2. Existing
  URLs stay valid.
- **Document scrolling**: the page scrolls the document, not an inner container (phone URL bars
  collapse, pull-to-refresh works, `sticky` resolves against the viewport). The phone header is
  `sticky top-0`; the desktop rail is `sticky top-0 h-dvh`. Ops uses the same frame.
- **Bottom nav steps aside on the Studio wizard** (`/app/studio` exactly, not runs or replays;
  `isBottomNavHidden` in `lib/nav/seller-menu.ts`): it leaves a `[data-bottom-nav="hidden"]`
  marker that sets `--bottom-nav-offset` to 0, so the step bar owns the bottom edge.
- Skip link to `#main-content`. Pages use `PageContainer` + `PageHeader`.

### Ops (`/ops`)

Same rail grammar (`components/ops/ops-shell.tsx`, `ops-nav.tsx`) with a teal `OPS` tag, dense
mode (body 14/20, 36px table rows), KPI row of `StatCard`s and tables with tabular numbers.
Destinations come from `OPS_MENU`.

## Page patterns

- **Home hub (Beranda)**: clay header block (greeting, credits, brand score as StatCard `block`
  tiles), teal next-moment card (Planner), a "continue" item, recent results, self-test launcher.
  New sellers see a 3-item checklist (upload photos, set up brand kit, first promo).
- **Studio**: 3 steps (Produk, Promo, Gaya) in a wizard with the step in the URL (`?step=2`),
  a stepper, smart defaults, an "Opsi lain" sheet for advanced fields, inline precheck and credit
  estimate, sticky "Buat promo" primary.
- **Run and result**: live timeline; the result leads with a full-width Guardian **verdict
  block** (teal pass, amber review, crimson refused) that states the checks in plain language,
  then large candidates, then sticky actions: Share to WhatsApp (espresso), Download pack (sand).
- **Library, Brand, History**: white cards and tables on canvas, photo grids with the 3px clay
  selected outline.
- **Login**: split layout. Clay panel (promise, three seeded demo product tiles labeled as demo)
  plus white form (email and password, Microsoft, demo). Mobile stacks a compact panel above the
  form. No-access, offline, error and not-found pages use the same panel grammar with one action.
- **Data-heavy pages** (`/app/health`, `/ops/health`): `PageHeader`, a filter bar that scrolls
  horizontally on phones, a StatCard row (1, 2, 4 columns), sections in
  `components/health/section-frame.tsx` (each with its own skeleton and error), chart wrappers,
  `DataTableShell` + `PaginationBar`. Small samples use a neutral hint, estimates an "estimasi"
  badge.
- **Overlays**: menus, popovers, selects, tooltips, toasts on a solid surface with a 1px
  `border-border-strong`; dialogs and sheets at 20px radius over `bg-scrim`; detail drawers from
  the right on desktop and as bottom sheets on mobile.

## Layout

- **Widths** (`components/layout/page-container.tsx`): two in practice. `xl` (default, every seller
  page) is centered at max 1280px; `full` (every ops page) is fluid. Gutters 16px on phones, 32px
  from md. `sm`, `md`, `lg` are legacy names that resolve to `xl`.
- **Page grid** (`components/layout/page-grid.tsx`): `<PageGrid variant="8-4" | "7-5" | "single">`
  with `<PageGridMain>` and `<PageGridAside sticky hideOnMobile>`. 12 columns from lg; 8/4 for
  wizards and forms with a working rail (live preview, summary), 7/5 for media-led pages (result,
  asset detail, account). Below lg the aside stacks under the main; `sticky` pins it at `top-6`
  from lg. A right rail must do work (preview, summary, examples), never filler.
- **Page header** (`components/layout/page-header.tsx`), one spec: `back` ({href, label} link above
  the title), `eyebrow`, `title`, `description`, `meta` (chips row), `actions` (right of the
  title, wraps under it on phones), `commandBar`, `compact` (phones: Title3 title, description
  hidden below sm; use on Studio and wizards), `divider` (off by default). The next block always
  sits 20px (24px from md) below it.
- **Notices**: quiet page-level notices (demo data, read-only, "advice, not legal clearance") are a
  `NoticeChip` (`components/ui/notice-chip.tsx`, tones `neutral` sand, `info` white with a clay
  icon, `warning` amber) in the header meta row, said once per page. `MessageBar` is for
  messages that need attention or an action: `info` is a calm sand bar (no blue), `success`
  teal, `warning` amber, `error` crimson.
- **Filters**: `components/ui/filter-dropdown.tsx` is the one filter control: `FilterSelect`
  (single choice, styled native select) and `FilterDropdown` (multiple choice popover). Both are
  44px pills that show the active value and turn clay tint while filtering. No native select
  forms or date fields above lists; hide filters when the list is empty.
- **Sticky bottom bars**: add `sticky bottom-above-nav md:bottom-0` (plus `-mx-4 md:mx-0` to
  bleed on phones). It sits above the phone bottom nav, and at the bottom edge with safe-area
  padding where the nav is hidden. Never hard-code `bottom-14` or the nav height.

## Mandated building blocks

- **`components/ui/stat-card.tsx`**: every KPI or summary tile. `variant="default"` is a white
  card with a tinted icon badge; `variant="block"` turns the tile into a solid color block with
  white text (`tone`: `clay`/`brand`, `teal`/`green`, `espresso`, `orange` (clay-700), `purple`
  (espresso-500), `red` (crimson)). Use `teal` or `green` for good, `red` only for failures.
- **`components/data/data-table-shell.tsx`** + **`pagination-bar.tsx`**: every list or table.
- **`components/charts/`**: theme-aware Recharts wrappers reading `--chart-*` tokens.
- **`PageContainer` / `PageHeader` / `SectionHeader`** (`components/layout/`): page rhythm.
- **`components/ui/*`** primitives (button, input, select, tabs, stepper, message-bar, drawer,
  dialog, toast, tag, badge, state-shell) before any new variant.
  Button variants: `primary` (clay), `outline`/`secondary` (sand), `dark` (espresso), `subtle`,
  `transparent`, `destructive` (crimson), `link`; sizes `default` 44px, `lg` 48px, `sm` 36px.
- **`components/layout/command-palette.tsx`**: Ctrl/Cmd+K wayfinding (desktop).

## Logo and brand assets

- **Mark**: `components/seller/brand-mark.tsx` exports `BrandMark` (clay tile with a white photo
  frame whose lower right corner is guarded by a teal block) and `BrandLockup` (mark plus the
  `APP_CONFIG.name` wordmark in the display face).
- **PWA icons**: `public/icons/*.png`, written by `scripts/generate-icons.mjs` with the same
  geometry (maskable keeps the safe zone). `app/manifest.ts` and `APP_CONFIG.themeColor`
  (`#C8502D`) set the theme color.
- **MII** (the builder, a Microsoft partner in Indonesia) appears only as a builder credit, never
  as the product identity.

## Anti-patterns

Impeccable calibration: cream + terracotta is a known AI-default cluster. JagaRupa avoids it by
construction. Do not ship:

- Cream or beige grounds with a serif display and scattered terracotta accents.
- Glass, acrylic, backdrop blur, box-shadows, drop shadows, glows, gradient fills or borders,
  sheens (all shadow and blur tokens resolve to `none` / `0`; legacy `glass`, `acrylic`,
  `hover-lift`, `bg-brand-gradient*`, `brand-glow`, `cta-sheen` are deprecated no-ops or flat
  fills).
- Purple anywhere as a brand or accent color, purple gradients.
- Grids of identical cards with icon + title + text; vary the composition and lead with blocks,
  photos or numbers.
- Sparkle, wand or "AI magic" icons; emoji as icons.
- Clay used for errors or bad data; multiple primary buttons on one screen.
- Raw hex in components, hardcoded chart colors, inverted color blocks in dark mode.

## Theming

- Theme is resolved server-side in `app/layout.tsx` from the `theme` cookie (no flash). Light is
  the default; `components/layout/theme-toggle.tsx` persists the choice.
- Alias tokens are declared on `:root, .dark` so they resolve per theme wherever `.dark` sits.
- Verify every screen in light and dark, at 360 to 390px and 1440px, with long Bahasa strings.
