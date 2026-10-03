# JagaRupa design language and UX revamp: design

Date: 2026-10-03. Status: approved in brainstorming (visual companion). Becomes Spec Kit feature
`017-jagarupa-design-language` (spec.md is generated from this doc by `/speckit.specify`).

## 1. Decisions (user-approved)

| Topic | Decision |
|---|---|
| Scope | Everything: seller app, public pages (login, no-access, offline, errors), ops console |
| Identity | Replace Fluent 2 / MII-blue with a JagaRupa-owned design language. Still pure flat and anti-slop. Amend constitution VII and XII (MINOR, v2.4.0) |
| Palette | **Terakota v2**: clay + teal own whole regions (color blocking), white work surfaces (not cream), espresso ink and rails |
| Type | **Bricolage Grotesque** (display, headings, KPI numbers) + **Onest** (UI, body, forms, tables). Mono: JetBrains Mono (IDs, traces, hashes). All OFL via `next/font/google` |
| Seller IA | **Hub + center Create**: Beranda, Pustaka, [Buat], Riwayat, Merek. Akun moves to header avatar |
| Studio | 3 steps (Product, Promo, Style) instead of one form with 11 sections |
| Token migration | Remap values first (global repaint), then a separate mechanical codemod renames Fluent token names to JagaRupa role names |
| Product truth | PRODUCT.md (impeccable) approved; committed at repo root |

Impeccable calibration note recorded: cream + terracotta is a known AI-default cluster. Mitigation is
binding: white work surfaces, clay and teal as full regions (header blocks, verdict blocks, action
cards, login panel), never as scattered accents on cream; no serif display.

## 2. Visual system

### 2.1 Color roles (light)

| Role | Value | Use |
|---|---|---|
| `clay-500` (primary) | `#C8502D` | Primary actions, Create button, home header block, login panel. White text 4.52:1 |
| `clay-600` (hover) / `clay-700` (pressed) | `#B5451F` / `#9A3A1A` | Primary hover / pressed |
| `clay-50/100` | `#FBEEE8` / `#F6D9CC` | Selected tint, avatar, subtle brand fill |
| `teal-500` (secondary, positive) | `#0E7C7B` | Next-moment card, Guardian pass block, brand score tile, positive data. White 5.01:1 |
| `teal-600` | `#0B6968` | Hover |
| `teal-tint` / `teal-fg` | `#D8F1EF` / `#0A4F4D` | Success chips (7.93:1) |
| `espresso` (ink) | `#1F1A17` | Text, secondary dark buttons, desktop rail. On white 17.24:1 |
| `muted-fg` | `#6E625A` | Secondary text (5.90:1) |
| `surface` | `#FFFFFF` | Cards, work surfaces, forms |
| `canvas` | `#F7F3EF` | Page background behind cards (only a slight warm grey, never cream-dominant) |
| `sand` | `#F4EEE8` | Wells, secondary buttons, chips |
| `line` / `line-strong` | `#EFE6DD` / `#DCCFC4` | 1px borders / inputs and overlays |
| `amber-tint` / `amber-fg` | `#FDEBD9` / `#8A4A0B` | Warning ("perlu dicek") 5.89:1 |
| `crimson` (danger) | `#B4232F` | Errors, refusals, blocked. Distinct hue from clay |
| `scrim` | espresso at solid 60% mix | Modal backdrop |

### 2.2 Color roles (dark)

Canvas `#171311`, surface `#211B18`, raised `#2B2420`, line `#3A322D`, ink `#F3EBE4` (15.66:1),
muted `#A89A90` (6.76:1), clay-400 `#E57A55` (6.37:1, espresso text on it 5.95:1), teal-400
`#3FB3B0` (7.28:1). Color blocks keep clay-500 / teal-500 fills with white text.

### 2.3 Data viz

`chart-1` clay, `chart-2` teal, `chart-3` espresso-500 `#5A4E46`, `chart-4` amber `#B7791F` (3.64:1 on white),
`chart-5` dusty blue `#4F7CA8`, `chart-6` olive `#7A8B3A`. Good = teal, bad = crimson, never
clay for "bad".

### 2.4 Type ramp

| Token | Size / line | Face, weight |
|---|---|---|
| `display` | 40/44 | Bricolage 800, -0.02em |
| `title1` | 32/36 | Bricolage 800 |
| `title2` | 24/28 | Bricolage 700 |
| `title3` | 20/26 | Bricolage 700 |
| `subtitle` | 16/22 | Onest 600 |
| `body` | 15/22 (mobile) 14/20 (desktop dense, ops) | Onest 400 |
| `caption` | 12/16 | Onest 500 |
| `kpi` | 22 to 40 | Bricolage 800, tabular-nums |

Phase 1 maps existing ramp utilities (`text-body`, `text-title2`...) to these values.

### 2.5 Shape, spacing, states

- Radii: controls 12px, cards 16px, sheets 20px top, chips and avatars full. Tap targets 44px min,
  primary buttons 48px on mobile.
- Pure flat: all shadow tokens stay `none`; no blur, gradients, glows. Separation by fill and 1px
  line. Overlays: surface + 1px `line-strong`.
- States: hover = one step darker fill; pressed = two steps; selected = 3px clay outline (media) or
  clay-50 fill + clay-700 text (lists, 6.18:1); focus = 2px clay outline with 2px offset, white
  (`focus-ring-inverse`) on clay, teal or espresso blocks.
- Motion: 150 to 200ms ease-out (`ease-jr`), reduced motion respected. No decorative animation;
  step transitions slide 8px.
- Icons: lucide at 1.75 stroke. No sparkles, no emoji-as-icons.

## 3. Information architecture

### 3.1 Seller (mobile bottom nav, desktop rail)

| Slot | Route | Contains |
|---|---|---|
| Beranda | `/app` | Clay header block (greeting, credits, brand score), next moment card (Planner), "continue" item, recent results, self-test launcher |
| Pustaka | `/app/library` | Photos / Campaigns switcher, upload |
| **Buat** (center, clay) | `/app/studio` | 3-step Studio, runs, replays |
| Riwayat | `/app/runs` | Run history with plain statuses |
| Merek | `/app/brand` | Brand Kit + **Kesehatan** tab. Routes stay (`/app/brand`, `/app/health`); a shared `BrandTabs` (Kit, Kesehatan) sits on both, and Merek is active for `/app/health/*` |
| Avatar menu (header) | `/app/account` | Account, shop settings, engines, rules, audit, language, theme, sign out, ops link |

Planner (`/app/planner`) is entered from Beranda's moment card and Studio step 2 ("pakai rencana").
Existing URLs stay valid (no deep-link breakage); only nav membership and active-state rules change.

Desktop: espresso rail 232px, clay "Buat promo" button on top, then Beranda, Pustaka, Riwayat,
Merek, account at the bottom. Header slims to page title + avatar on mobile only.

### 3.2 Ops

Same rail grammar, `OPS` teal tag, dense mode (body 14/20, table rows 36px), KPI row, tables with
tabular numbers. Destinations unchanged (`OPS_MENU`).

### 3.3 Public

Login: split layout, clay panel (promise, three seeded demo product tiles, labeled as demo) +
white form (email/password, Microsoft, demo). Mobile stacks panel (compact) above form.
No-access, offline, error, not-found: same panel grammar, one action each.

## 4. Key flows

### 4.1 Studio: 3 steps

`BriefFormUmkm` (812 lines) is split into a wizard shell plus three step components that share one
form state and produce the **identical** request payload (no contract change):

1. **Produk**: product picker grid from the library (plus "foto baru" upload shortcut).
2. **Promo**: occasion chips, promo type and price, channels (smart defaults: Shopee + WA Status).
3. **Gaya**: style preset cards; "Opsi lain" sheet holds details/claims, display, style refs,
   languages, image engine; precheck verdict + credit estimate inline; sticky "Buat promo".

Prefill routes (`fromRunId`, `revisionOf`, `styleRef`, planner handoff) jump to the first step with
missing required fields. Validation errors route the user to the owning step. Step is in the URL
(`?step=2`) so back button works.

### 4.2 Run and result

Live timeline unchanged in behavior, restyled. Result screen leads with a full-width Guardian
verdict block (teal pass, amber review, crimson refused) stating checks passed in plain language,
then large candidates, then sticky actions: Share to WhatsApp (espresso), Download pack (sand).

### 4.3 Home

Server-rendered; health card stays in Suspense. Empty state for new sellers is a 3-item checklist
(upload photos, set up brand kit, first promo).

## 5. Architecture and code units

- `app/globals.css`: rewrite `:root` / `.dark` values to Terakota v2; keep variable names in phase 1.
- `app/layout.tsx`: `next/font` for Bricolage Grotesque, Onest, JetBrains Mono; theme-color meta.
- `components/ui/*`: restyle primitives (button, input, select, card, badge/tag, tabs, dialog,
  drawer, toast, message-bar, stat-card, table, stepper, empty-state, skeleton).
- `components/layout/*` + `components/seller/*`: new `AppShell` (rail, slim header, bottom nav with
  center Create), avatar menu; delete Fluent app-bar pieces no longer used.
- `components/ops/*` + `app/(ops)/ops/layout.tsx`: ops shell on the shared rail.
- `lib/nav/seller-menu.ts`: new `SELLER_MENU` (home, library, create, runs, brand), `isSellerNavActive`
  rules, account entries list.
- `components/campaign/brief/*`: wizard shell, step components, `use-brief-form` hook extracted from
  `brief-form-umkm.tsx`.
- `components/campaign/result-view.tsx`: verdict block.
- `messages/{en,id}.json`: new keys for nav, steps, home, verdict, login; both languages.
- `public/icons/*`, `app/manifest.ts`: JagaRupa mark (clay tile, wordmark initial), theme colors.
- Phase 2 codemod: `scripts/codemods/rename-tokens.ts` maps Fluent names to role names
  (`neutral-bg1` to `surface`, `neutral-fg3` to `muted-foreground`, `ease-fluent` to `ease-jr`...).

## 6. Governance and docs

- Constitution 2.4.0: VII and XII reference "JagaRupa design language (pure flat, anti-slop)" and
  `.agent/docs/brand-guidelines.md` instead of Fluent 2.
- Doc 20 UI rules updated; AGENTS.md, CLAUDE.md, GEMINI.md design paragraphs updated.
- `.agent/docs/brand-guidelines.md` rewritten; `DESIGN.md` generated at finish by impeccable
  `document`; PRODUCT.md at root.

## 7. Error handling and states

Every restyled page keeps loading (skeleton), empty, error (retry) and demo-forbidden (403) states.
Wizard keeps server validation messages mapped to fields and steps. No new network calls.

## 8. Testing and verification

- `bun run typecheck`, `bun run lint`, `bun run test:e2e`; update `e2e/nav.spec.ts` (Proses to
  Riwayat, Akun via avatar) and planner/brand specs touched by IA moves.
- Studio wizard: payload equality check (same JSON as old form for a fixture brief).
- Impeccable `detect` over changed UI once; contrast spot check light/dark.
- Screenshots: mobile 390px and desktop 1440px, light and dark, for home, studio steps, result,
  library, brand, login, ops health.

## 9. Out of scope

Backend, API contracts, generated image styling (brand kits), new features, copy rewrites beyond
new nav/step/verdict strings.
