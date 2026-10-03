---
name: JagaRupa
description: On-brand campaign image studio for Indonesian UMKM sellers. Terakota v2, pure flat.
colors:
  clay: "#C8502D"
  clay-hover: "#B5451F"
  clay-pressed: "#9A3A1A"
  clay-tint: "#FBEEE8"
  clay-light: "#E57A55"
  teal: "#0E7C7B"
  teal-hover: "#0B6968"
  teal-tint: "#E6F5F3"
  teal-ink: "#0A4F4D"
  espresso: "#1F1A17"
  espresso-raised: "#3A322D"
  ink-soft: "#3D3430"
  muted: "#6E625A"
  surface: "#FFFFFF"
  canvas: "#F7F3EF"
  sand: "#F4EEE8"
  sand-deep: "#E9DFD6"
  line: "#EFE6DD"
  line-strong: "#D4C5B8"
  input-stroke: "#A08F83"
  amber-tint: "#FDF1E3"
  amber-ink: "#8A4A0B"
  crimson: "#B4232F"
  crimson-tint: "#FCEBED"
  info-blue: "#3F6E9A"
  info-tint: "#EAF1F8"
  dark-canvas: "#171311"
  dark-surface: "#211B18"
  dark-ink: "#F3EBE4"
  dark-ink-soft: "#D9CEC5"
  dark-muted: "#A89A90"
  dark-raised: "#2B2420"
  clay-light-hover: "#EC9373"
  chart-amber: "#B7791F"
  chart-blue: "#4F7CA8"
  chart-olive: "#7A8B3A"
typography:
  display:
    fontFamily: "Bricolage Grotesque, Onest, ui-sans-serif, system-ui, sans-serif"
    fontSize: "2.5rem"
    fontWeight: 800
    lineHeight: "2.75rem"
    letterSpacing: "-0.015em"
  headline:
    fontFamily: "Bricolage Grotesque, Onest, ui-sans-serif, system-ui, sans-serif"
    fontSize: "2rem"
    fontWeight: 800
    lineHeight: "2.25rem"
    letterSpacing: "-0.015em"
  title:
    fontFamily: "Bricolage Grotesque, Onest, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 700
    lineHeight: "1.75rem"
    letterSpacing: "-0.015em"
  title-small:
    fontFamily: "Bricolage Grotesque, Onest, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 700
    lineHeight: "1.625rem"
  subtitle:
    fontFamily: "Onest, ui-sans-serif, system-ui, sans-serif"
    fontSize: "1rem"
    fontWeight: 600
    lineHeight: "1.375rem"
  body:
    fontFamily: "Onest, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 400
    lineHeight: "1.375rem"
  label:
    fontFamily: "Onest, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.75rem"
    fontWeight: 500
    lineHeight: "1rem"
  badge-count:
    fontFamily: "Onest, ui-sans-serif, system-ui, sans-serif"
    fontSize: "0.625rem"
    fontWeight: 700
    lineHeight: "1"
  mono:
    fontFamily: "JetBrains Mono, ui-monospace, Cascadia Code, Consolas, monospace"
    fontSize: "0.8125rem"
    fontWeight: 400
    lineHeight: "1.25rem"
rounded:
  xs: "4px"
  sm: "6px"
  md: "12px"
  lg: "16px"
  2xl: "20px"
  3xl: "24px"
  full: "9999px"
spacing:
  xs: "4px"
  sm: "8px"
  md: "16px"
  lg: "24px"
  xl: "32px"
  target: "44px"
components:
  button-primary:
    backgroundColor: "{colors.clay}"
    textColor: "{colors.surface}"
    rounded: "{rounded.md}"
    height: "44px"
    padding: "0 16px"
  button-primary-hover:
    backgroundColor: "{colors.clay-hover}"
  button-primary-active:
    backgroundColor: "{colors.clay-pressed}"
  button-dark:
    backgroundColor: "{colors.espresso}"
    textColor: "{colors.surface}"
    rounded: "{rounded.md}"
    height: "44px"
  button-secondary:
    backgroundColor: "{colors.sand}"
    textColor: "{colors.espresso}"
    rounded: "{rounded.md}"
    height: "44px"
  button-outline:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.espresso}"
    rounded: "{rounded.md}"
    height: "44px"
  input:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.espresso}"
    rounded: "{rounded.md}"
    height: "44px"
    padding: "0 12px"
  card:
    backgroundColor: "{colors.surface}"
    textColor: "{colors.espresso}"
    rounded: "{rounded.lg}"
    padding: "16px"
  chip:
    backgroundColor: "{colors.sand}"
    textColor: "{colors.espresso}"
    rounded: "{rounded.full}"
    height: "44px"
    padding: "0 16px"
  chip-selected:
    backgroundColor: "{colors.espresso}"
    textColor: "{colors.surface}"
  pill-success:
    backgroundColor: "{colors.teal-tint}"
    textColor: "{colors.teal-ink}"
    rounded: "{rounded.full}"
    height: "24px"
  pill-warning:
    backgroundColor: "{colors.amber-tint}"
    textColor: "{colors.amber-ink}"
    rounded: "{rounded.full}"
    height: "24px"
  verdict-pass:
    backgroundColor: "{colors.teal}"
    textColor: "{colors.surface}"
    rounded: "{rounded.2xl}"
    padding: "20px"
  verdict-blocked:
    backgroundColor: "{colors.crimson}"
    textColor: "{colors.surface}"
    rounded: "{rounded.2xl}"
    padding: "20px"
  nav-rail:
    backgroundColor: "{colors.espresso}"
    textColor: "#E9DED4"
    width: "232px"
  nav-rail-active:
    backgroundColor: "{colors.espresso-raised}"
    textColor: "{colors.surface}"
    rounded: "{rounded.md}"
  bottom-nav-create:
    backgroundColor: "{colors.clay}"
    textColor: "{colors.surface}"
    rounded: "{rounded.2xl}"
    size: "56px"
---

# Design System: JagaRupa

Generated from the built system (impeccable `document`, scan mode) on 2026-10-03, after the spec 017
redesign. Tokens live in `app/globals.css`; the prose guide with every token name is
`.agent/docs/brand-guidelines.md`. If they ever disagree, `app/globals.css` wins.

## Overview

**Creative north star: The Market Stall Studio.** Honest goods, bold signage, a tidy counter.
A seller's stall at the pasar is flat, colorful and organized: big painted signs say what matters,
the produce is the star, and everything else stays out of the way. JagaRupa works the same way.
White work surfaces sit on a warm canvas, the seller's real product photos are the largest things
on screen, and color arrives as whole blocks of clay or teal that carry one message each: "start
here", "this passed", "this needs you".

The system is pure flat by conviction, not omission: no shadows, blur, gradients or glows, ever.
Separation comes from fill and 1px warm lines. It is premium through restraint and precise type,
and friendly through generous targets, plain Bahasa and English copy, and chunky shapes.

Two registers share one grammar. Sellers (mobile first, outdoors, on 4G) get focus: one obvious
next action, 44px targets, a bottom nav with a raised clay Create button. Operators in `/ops` get
density: 36px table rows, tabular numbers and a teal `OPS` tag on the same espresso rail.

Anti-references: the inherited Fluent 2 / Azure-portal admin look; the AI-default warm cream page
with a serif display and scattered terracotta accents; glassmorphism, purple gradients and
sparkle "AI" icons.

## Colors

### Primary

**Clay** (`#C8502D`) is the voice of action and the brand. Primary buttons, the center Create
button, the home header block, the login panel and the selected-photo outline. White text on clay
is 4.52:1, so text on clay is 16px semibold or larger. Hover `#B5451F`, pressed `#9A3A1A`. Clay
text on light surfaces uses `#B5451F` (4.96:1 on canvas). In dark theme clay lifts to `#E57A55`
with espresso text on it.

### Secondary

**Teal** (`#0E7C7B`) means "good" and "next". Guardian pass verdicts, the next promo moment card,
the brand score tile, positive data. Tint `#E6F5F3` with ink `#0A4F4D` (7.9:1) for success pills.

### Tertiary

**Espresso** (`#1F1A17`) is the ink and the frame: body text (17.2:1 on white), the desktop rail,
dark buttons (Share to WhatsApp), selected chips and tooltips.

### Neutral

Surface white `#FFFFFF` for every card, form and sheet. Canvas `#F7F3EF` behind them (a faint warm
grey, never the dominant field). Sand `#F4EEE8` for wells, secondary buttons and unselected chips.
Lines `#EFE6DD`, overlay strokes `#D4C5B8`, input strokes `#A08F83` (3.1:1). Muted text `#6E625A`
(5.9:1). Status: amber `#FDF1E3` / `#8A4A0B`, crimson `#B4232F` (tint `#FCEBED`), info blue
`#3F6E9A` (tint `#EAF1F8`). Dark theme: canvas `#171311`, surface `#211B18`, ink `#F3EBE4`.

### Named Rules

- **The Signage Rule:** clay and teal own whole regions (a header block, a verdict, an action
  card), one per message. Never sprinkle them as dots and borders across a neutral page.
- **The One Clay Rule:** one clay primary action per view. Secondary actions are espresso, sand or
  outline.
- **The Honest Signal Rule:** teal is good, crimson is bad, amber is "look at this", info blue is
  neutral news. Clay never means bad.
- **The White Counter Rule:** work happens on white. The warm canvas is the floor, not the table.

## Typography

Bricolage Grotesque (display, titles, KPI numbers) brings confident ink-trap character; Onest
(UI, body, forms, tables) stays clear and neutral at 15px; JetBrains Mono for IDs, hashes and
traces. All OFL, loaded through `next/font`.

### Hierarchy

| Role | Utility | Size / line | Face |
|---|---|---|---|
| Display | `text-large-title` | 40/44, 800 | Bricolage |
| Headline | `text-title1` | 32/36, 800 | Bricolage |
| Title | `text-title2` | 24/28, 700 | Bricolage |
| Title small | `text-title3` | 20/26, 700 | Bricolage |
| Subtitle | `text-subtitle` | 16/22, 600 | Onest |
| Body | `text-body` | 15/22 | Onest |
| Label | `text-caption` | 12/16, 500 | Onest |

Title utilities switch to the display face automatically (base layer in `globals.css`); add
`font-display` for numbers and `metric` for tabular figures.

### Named Rules

- **The Shop Sign Rule:** Bricolage only at title sizes and for numbers. Body copy is always Onest.
- **The Plain Words Rule:** sentence case everywhere, no tracked uppercase labels.

## Layout

Mobile first at 360px. Page padding 16px on phones, 32px from md. Seller pages use
`PageContainer` widths with 16 to 24px section gaps; photo grids are 2 columns on phones, 3 to 5 on
desktop. Desktop seller layout: 232px espresso rail on the left, content on the canvas, and a
sticky right summary column for multi-step flows (Studio). Sticky mobile action bars sit above the
bottom nav at `bottom-[calc(3.5rem+env(safe-area-inset-bottom))]`, `z-20`, with 20 to 24px bottom
padding so the raised Create button never covers a control. Ops uses the same rail with a dense
content area (36px rows, 14px body).

## Elevation & Depth

None. The system is flat: every shadow, drop-shadow and blur token resolves to `none`. Depth is
tonal: canvas, then white surface, then sand wells. Floating overlays (menus, popovers, dialogs,
sheets) are a solid surface with a 1px `line-strong` stroke; modal backdrops are a solid espresso
scrim at 60%.

### Named Rules

- **The Flat Stall Rule:** if you reach for a shadow, use a 1px line or a fill change instead.

## Shapes

Radii are friendly and consistent: 6px for checkboxes and small tags, 12px for controls, inputs
and buttons, 16px for cards and photos, 20px for dialogs, sheets and color blocks, full for chips,
pills and avatars. On phones dialogs and drawers become bottom sheets with 20px top corners and a
36x4px grab handle. Selected media gets a 3px clay outline; focus is a 2px clay outline at 2px
offset (white `focus-ring-inverse` on clay, teal or espresso blocks).

## Components

### Buttons

Height 44px (48px `lg` for the main mobile action), 12px radius, semibold, 18px icons at 1.75
stroke, 150ms `ease-jr` color transitions. Variants: `primary` clay, `dark` espresso, `secondary`
sand, `outline` white with a line (reads on the canvas), `subtle` transparent, `destructive`
crimson, `link`.

### Chips

Full pills, 44px tall in forms (occasions, channels, filters), sand when idle and espresso when
selected. Status pills are 24px with a tint and ink pair.

### Cards / Containers

White, 1px `#EFE6DD` line, 16px radius, 16px padding on phones, 20px from md. `StatCard` has a
`block` variant that turns the whole tile into a clay, teal or espresso block.

### Inputs / Fields

44px, white, 12px radius, 1px `#A08F83` stroke, hover darkens the stroke, focus turns it clay plus
the outline ring, errors turn it crimson with the message below.

### Navigation

Seller phones: slim white header (mark, shop name, bell, avatar menu = Akun) and a white bottom nav
with Home, Library, a raised 56px clay Create square, History and Brand. Seller desktop: espresso
rail with the lockup, a full-width clay "Create promo" button, then the destinations; active item
is an espresso-600 fill with a clay-400 bar. Ops: the same rail with a teal `OPS` tag.

### Guardian verdict block

The signature component. A full-width 20px-radius color block that leads every result: teal "Ready
to share, passed N of N checks", amber "Needs your review", crimson "Blocked" with the plain reason.
White text, one line of explanation, details folded below.

## Do's and Don'ts

### Do:

- Do let the seller's product photo be the largest element on the screen.
- Do give each screen one clay action and put everything else in espresso, sand or outline.
- Do use a full clay or teal block for the single most important message.
- Do keep every interactive target at 44px or more and every text pair at WCAG AA.
- Do write copy in both languages through `messages/{en,id}.json`, in plain, casual words.

### Don't:

- Don't use shadows, blur, gradients, glows or glass, anywhere.
- Don't build a cream page with a serif headline and scattered terracotta accents.
- Don't use sparkle, wand or emoji icons for "AI".
- Don't use clay to signal an error or a warning.
- Don't stack identical rounded card grids when a list, table or photo grid says it better.
