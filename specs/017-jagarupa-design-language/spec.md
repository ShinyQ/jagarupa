# Feature Specification: JagaRupa Design Language and UX Revamp

**Feature Branch**: `017-jagarupa-design-language`

**Created**: 2026-10-03

**Status**: Draft

**Input**: User description: "Replace the inherited Fluent 2 / MII-blue template look with a JagaRupa-owned design language (Terakota v2: clay and teal color blocking on white work surfaces, espresso ink and rails, Bricolage Grotesque + Onest + JetBrains Mono), still pure flat and anti-slop. Rework the seller information architecture into a hub with a center Create button (Beranda, Pustaka, Buat, Riwayat, Merek; Akun in the header avatar; Kesehatan as a Merek tab), split the Studio brief into 3 steps (Product, Promo, Style) with an identical request payload, lead the result with a Guardian verdict block, restyle every seller, public and ops surface, then rename Fluent token names to JagaRupa role names with a separate mechanical codemod. No backend or API contract changes." Source of truth: `specs/017-jagarupa-design-language/design.md` (approved in brainstorming on 2026-10-03).

## Overview

JagaRupa was seeded from the MII Template Dashboard and still looks like a Microsoft 365 admin center: Fluent 2 neutrals, MII blue, Segoe UI, a dense app bar and a Studio brief that is one long form with ten sections. That look reads as an enterprise tool, not as a friendly studio for a home seller on a phone, and it says nothing about JagaRupa itself. PRODUCT.md (approved 2026-10-03) asks for a premium yet UMKM-friendly identity, three taps to a result, visible proof and a UI that recedes around the seller's own product photos.

This feature gives JagaRupa its own design language and a simpler seller journey without touching the backend:

- **Terakota v2**: clay (`#C8502D`) and teal (`#0E7C7B`) own whole regions of the screen (home header block, verdict block, action cards, login panel), work surfaces are white, ink and the desktop rail are espresso (`#1F1A17`). Still pure flat: no shadows, blur, gradients or glows.
- **Type**: Bricolage Grotesque for display, headings and KPI numbers; Onest for UI, body, forms and tables; JetBrains Mono for IDs, traces and hashes.
- **Seller IA**: a hub with a center Create button: Beranda, Pustaka, [Buat], Riwayat, Merek. Akun moves into the header avatar menu; Kesehatan (brand health) becomes a tab of Merek.
- **Studio in 3 steps**: Produk, Promo, Gaya, producing exactly the same request as today.
- **Result verdict first**: a full-width Guardian verdict block states in plain language whether the promo is safe to share.
- **Public and ops**: login, no-access, offline and error pages share one panel grammar; the ops console moves onto the same rail grammar in a dense mode.
- **Token names**: values are remapped first (a global repaint with no markup change); a later, separate codemod renames Fluent token names to JagaRupa role names.

Hero journey: Bu Sari (sambal and keripik, WhatsApp and Shopee) opens JagaRupa on her phone. Beranda greets her on a clay header block with her credits and brand score; a teal card says 11.11 is in 9 days. She taps the clay Buat button in the middle of the bottom bar, picks "Sambal Bawang" from her photos (Produk), taps the 11.11 chip and enters her promo price with Shopee and WA Status already selected (Promo), keeps her "Hangat Dapur" style, sees "Siap dibuat, 4 kredit" and taps Buat promo (Gaya). The result opens with a teal block: "Aman dibagikan: 6 dari 6 cek lolos", then her images, then Share to WhatsApp.

Depends on: 001 (seller shell, session, demo policy, i18n files, PWA manifest, self-test), 003 (library, upload, SKU clusters), 004 (Brand Kit pages and style presets), 006 (Studio brief form, CampaignBrief v1, estimate and pre-check, run timeline, result view), 007 (Guardian verdict and findings), 008 (rules list, pre-check panel), 009 (listing pack export, share to WhatsApp), 010 (approval by export, audit records, notifications), 011 (campaign library, style references), 013 (brand health pages and home health card, ops health), 014 (planner entry card and planner pages), 016 (ops eval, labels, studies, calibration, traces, public rating page). No backend feature is changed.

Sources of truth: `specs/017-jagarupa-design-language/design.md` (all design decisions), `PRODUCT.md` (users, principles, accessibility), `.specify/memory/constitution.md` v2.4.0 (VII and XII amended for this feature), `docs/research/technical/20-anti-ai-slop.md` section 1.3 (UI tells U1 to U5), `.agent/docs/brand-guidelines.md` (rewritten by this feature).

### Terms

- **Design language**: the JagaRupa set of color roles, type ramp, shape, state, motion and icon rules defined in this spec, replacing Fluent 2 / MII blue.
- **Color block**: a whole region (header block, verdict block, action card, login panel) filled with clay or teal and carrying white text, as opposed to a small accent on a neutral ground.
- **Work surface**: a white card, form or sheet where the seller does work; it sits on the slightly warm canvas.
- **Role token**: a design token named by its role (`surface`, `canvas`, `ink`, `muted-foreground`, `line`, `clay-500`, `teal-500`) rather than by a Fluent slot (`neutral-bg1`, `neutral-fg3`, `neutral-stroke2`).
- **Value remap**: phase 1 of the token migration; existing token and utility names keep working but carry Terakota v2 values.
- **Rename codemod**: phase 2; a mechanical script that rewrites Fluent token and utility names to role names across the codebase with no visual change.
- **Destination**: one of the five seller navigation slots (Beranda, Pustaka, Buat, Riwayat, Merek).
- **Rail**: the desktop vertical navigation column (espresso, 232 px wide) shared by seller and ops shells.
- **Account menu**: the menu opened from the avatar (mobile header, bottom of the desktop rail) that holds account, settings, language, theme, sign out and the ops link.
- **Brand tabs**: the Kit and Kesehatan tabs shown on Merek pages.
- **Studio wizard**: the 3-step Studio brief (Produk, Promo, Gaya) built over one shared form state.
- **Verdict block**: the full-width color block at the top of a result that states the Guardian outcome in plain language.
- **Dense mode**: the ops variant of the design language (body 14/20, table rows 36 px, tabular numbers).
- **Panel grammar**: the public page layout of a clay panel next to (desktop) or above (mobile) a white content area with one action.

## Clarifications

### Session 2026-10-03

Decisions taken in the brainstorming session with the user (visual companion) and recorded in `design.md`; no open questions remain, so no interactive clarify was run.

- Q: Which palette replaces Fluent 2 / MII blue? → A: Terakota v2: clay `#C8502D` (primary, Create, home header block, login panel) and teal `#0E7C7B` (secondary and positive: next-moment card, Guardian pass block, brand score) used as whole color blocks on white work surfaces, espresso `#1F1A17` ink and desktop rail, a slightly warm canvas `#F7F3EF` only behind cards; never scattered accents on cream, never a serif display (impeccable calibration: cream plus terracotta is a known AI-default cluster, doc 20 U5).
- Q: Which typefaces? → A: Bricolage Grotesque (display, headings, KPI numbers), Onest (UI, body, forms, tables) and JetBrains Mono (IDs, traces, hashes), all OFL, bundled with the app at build time.
- Q: How is the seller app navigated? → A: Hub plus center Create: Beranda, Pustaka, [Buat] (center, clay), Riwayat, Merek on the mobile bottom bar and the desktop rail; all existing URLs stay valid and only nav membership and active-state rules change.
- Q: Where does brand health live? → A: As the Kesehatan tab of Merek: shared brand tabs (Kit, Kesehatan) on `/app/brand` and `/app/health`; Merek is the active destination for `/app/health/*`; routes are unchanged.
- Q: Where does Akun go? → A: Into the header avatar menu (mobile header, bottom of the desktop rail): account, shop settings, engines, rules, audit, language, theme, sign out and, for platform operators, the ops link.
- Q: How are tokens migrated? → A: Remap values first (global repaint, token names unchanged), then a separate mechanical codemod renames Fluent token names to JagaRupa role names with no visual change.
- Q: What is in scope? → A: Seller app, public pages (login, no-access, offline, error, not-found and the public rating page) and the ops console. Backend, API contracts, generated image styling and new features are out of scope.
- Q: How is the Studio brief simplified? → A: Three steps (Produk, Promo, Gaya) over one shared form state that produces the identical CampaignBrief request; optional fields move into an "Opsi lain" sheet on the Gaya step; the step is in the URL.
- Q: Does the constitution change? → A: Yes, MINOR amendment v2.4.0 (2026-10-03): VII and XII now reference the JagaRupa design language and `.agent/docs/brand-guidelines.md` instead of Fluent 2; doc 20 section 1.3 gains U5; PRODUCT.md is committed at the repo root.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - A JagaRupa look and a seller shell with a center Create button (Priority: P1)

Bu Sari opens JagaRupa on her phone and sees a warm, confident app that is clearly JagaRupa, not a Microsoft admin page: white cards on a slightly warm canvas, clay and teal blocks, a friendly grotesk headline face. The bottom bar has five places: Beranda, Pustaka, a clay Buat button in the middle, Riwayat and Merek. Her account, language, theme and sign out sit behind her avatar in the header. On a laptop the same destinations sit on a dark espresso rail with a clay "Buat promo" button at the top and her account at the bottom. Every link she saved or got in a notification still opens the same page.

**Why this priority**: Every other story builds on the tokens, fonts, primitives and shell. A value remap alone already repaints all existing screens, so this slice ships a visible identity change with low risk and fixes the navigation the seller uses on every visit.

**Independent Test**: With only the foundation and shell in place, open every seller route on a 390 px phone viewport and a 1440 px desktop viewport in light and dark themes: no MII blue anywhere, Onest and Bricolage Grotesque render, the bottom bar shows 5 links in the order Beranda, Pustaka, Buat, Riwayat, Merek with Buat in clay, the desktop rail shows the same destinations, the avatar menu opens account entries, Merek is active on `/app/health`, and every route that existed before still returns a page with an h1.

**Acceptance Scenarios**:

1. **Given** any seller page in the light theme, **When** it renders, **Then** primary actions are clay `#C8502D` with white text, text is espresso `#1F1A17` on white, the page background is canvas `#F7F3EF`, cards are white with a 1 px line border, and no element has a shadow, blur, gradient or glow.
2. **Given** the dark theme, **When** any seller page renders, **Then** canvas is `#171311`, surfaces `#211B18`, ink `#F3EBE4`, clay and teal color blocks keep their 500 fills with white text, and all text pairs meet WCAG 2.2 AA.
3. **Given** a 390 px wide phone, **When** the seller looks at the bottom bar, **Then** it has exactly 5 links in the order Beranda, Pustaka, Buat, Riwayat, Merek, the center Buat link is a clay filled control, every target is at least 44 px, and the bar respects the safe area.
4. **Given** a 1440 px desktop, **When** the seller page renders, **Then** an espresso rail 232 px wide shows the JagaRupa mark, a clay "Buat promo" button, Beranda, Pustaka, Riwayat, Merek, and the account avatar at the bottom; the bottom bar is hidden.
5. **Given** the seller is on `/app/health/safety`, **When** the navigation renders, **Then** Merek is the active destination and the brand tabs show Kesehatan as selected; **Given** `/app/planner`, **Then** Buat is active; **Given** `/app/campaigns/{id}`, **Then** Pustaka is active; **Given** `/app/settings`, **Then** no destination is active and the avatar shows a selected state.
6. **Given** the seller taps her avatar, **When** the account menu opens, **Then** it lists Akun, Pengaturan toko, Mesin gambar, Aturan yang dicek, Catatan audit, Bahasa, Tema and Keluar, plus a Konsol ops link only for platform operators, and it is fully usable with a keyboard and a screen reader.
7. **Given** any URL that existed before this feature (for example `/app/brand/history`, `/app/health/rules`, `/app/account/audit/{id}`, `/app/studio?fromRunId=...`), **When** it is opened, **Then** the same page renders without a redirect or error.
8. **Given** the installed PWA, **When** the seller looks at the home screen icon and the browser chrome, **Then** they show the JagaRupa mark on a clay tile and a clay theme color, not MII blue.

---

### User Story 2 - Studio in three steps: Produk, Promo, Gaya (Priority: P1)

Bu Sari taps Buat. Instead of one long form she sees step 1 of 3, Produk: a grid of her product photos with a "Foto baru" shortcut. She picks Sambal Bawang and taps Lanjut. Step 2, Promo: occasion chips (she taps 11.11), promo type and price, and channels already set to Shopee and WA Status. Step 3, Gaya: her style presets as cards, "Opsi lain" for details and claims, display, style references, languages and image engine, and right above the sticky Buat promo button the pre-check verdict and "4 kredit, sekitar Rp2.500". The back button takes her to the previous step without losing anything.

**Why this priority**: The Studio brief is the core action of the product (three taps to a result). Ten sections on one screen are the main source of drop-off and confusion for low-skill sellers on 4G.

**Independent Test**: For a fixed set of fixture briefs (no prefill, `fromRunId`, `revisionOf`, `styleRef`, promo with prices, claims and style references), drive the wizard and the previous form with the same inputs and compare the request: the JSON sent to start a campaign run is identical. Then on a 390 px phone complete a brief with defaults in at most 5 taps from Beranda (Buat, product, Lanjut, Lanjut, Buat promo).

**Acceptance Scenarios**:

1. **Given** the seller opens Studio with no prefill, **When** the wizard renders, **Then** it shows step 1 Produk, a step indicator "1 dari 3", and the URL carries `?step=1`.
2. **Given** step 1 with no product selected, **When** the seller taps Lanjut, **Then** the wizard stays on step 1 and marks the product field as required; **Given** a product is selected, **Then** step 2 opens with an 8 px slide (no slide when reduced motion is on).
3. **Given** step 2 for a seller without prefill, **When** it renders, **Then** channels default to Shopee and WA Status when both are offered by the campaign options, the goal and occasion chips, promo type and price fields follow the existing brief rules, and a "Pakai rencana" link opens the planner.
4. **Given** step 3, **When** it renders, **Then** it shows style preset cards with the brand default selected, an "Opsi lain" sheet holding details and claims, display, style references, languages and image engine (with a count of changed options), the pre-check verdict and the credit estimate inline, and a sticky Buat promo button at least 48 px tall on mobile.
5. **Given** the same inputs, **When** the seller taps Buat promo in the wizard, **Then** the request body equals, field for field, the request the previous one-page form would have sent.
6. **Given** `/app/studio?fromRunId=r-...` whose restored brief is complete, **When** it opens, **Then** the wizard lands on step 3; **Given** a restored brief whose product no longer exists, **Then** it lands on step 1 with a notice.
7. **Given** the server refuses the brief with a field error on a step-1 or step-2 field while the seller is on step 3, **When** the refusal arrives, **Then** the wizard moves to the owning step, focuses the field, shows the existing message, and marks that step with an error state in the step indicator.
8. **Given** the seller is on step 3, **When** she presses the browser back button, **Then** step 2 shows with all entered values kept; **Given** she opens `?step=3` directly with no prefill, **Then** the wizard moves to step 1 because required fields are missing.
9. **Given** any step, **When** the seller looks for a free prompt box, **Then** there is none (constitution VII).

---

### User Story 3 - Beranda as a hub and a result that leads with the verdict (Priority: P2)

On Beranda Bu Sari sees a clay header block with a greeting, her credits and her brand score, a teal card for her next selling moment from the planner, a "Lanjutkan" item for the promo she has not finished checking, her recent results and the self-test launcher. A brand-new seller instead sees a short checklist: upload photos, set up the brand kit, make a first promo. When a run finishes, the result opens with a full-width verdict block (teal "Aman dibagikan", amber "Perlu dicek", crimson "Ditolak") that says how many checks passed in plain words, then large candidate images, then sticky Share to WhatsApp and Download pack buttons.

**Why this priority**: Beranda and the result are the two screens that carry product principles 1 and 2 (one obvious next action, show the proof). They depend on the shell (US1) but not on the Studio wizard.

**Independent Test**: As the demo tenant on 390 px and 1440 px, open Beranda (header block, moment card, continue item, recent results, self-test), then open a seeded finished run in each verdict state; as a tenant with no photos, brand kit or runs, open Beranda and see the 3-item checklist. Confirm no new network requests compared with the previous Beranda and result pages.

**Acceptance Scenarios**:

1. **Given** the demo tenant, **When** Beranda loads, **Then** a clay header block shows a greeting with the shop name, the credit balance and the brand score; the brand score streams in with a skeleton so the page never waits for it.
2. **Given** an upcoming planner moment, **When** Beranda renders, **Then** a teal next-moment card names the moment and the days left and opens the planner; **Given** no upcoming moment, **Then** the card offers to open the planner.
3. **Given** a run that is still running or a result awaiting the seller's check, **When** Beranda renders, **Then** a "Lanjutkan" item links to it; recent results follow; the self-test launcher is still available.
4. **Given** a new tenant with no photos, no brand kit and no runs, **When** Beranda renders, **Then** it shows a 3-item checklist (Unggah foto produk, Siapkan brand kit, Buat promo pertama) with done marks from existing data, and the checklist disappears once all three are done.
5. **Given** a finished campaign result whose Guardian verdict passed, **When** it opens, **Then** a full-width teal block states "Aman dibagikan" and the number of checks passed in plain language; **Given** a borderline verdict, **Then** an amber "Perlu dicek" block lists what to check; **Given** a refused or blocked result, **Then** a crimson "Ditolak" block explains why with the rule ids and fix hints.
6. **Given** a passing result on a phone, **When** the seller scrolls, **Then** candidates are shown large and a sticky action bar keeps Share to WhatsApp (espresso) and Download pack (sand) in reach; blocked assets still cannot be exported and the export still records her approval.

---

### User Story 4 - Every other seller screen in the new language (Priority: P2)

Pustaka, Riwayat, Merek (Kit and Kesehatan), the planner, the campaign library, account, settings, engines, rules, audit records, Studio replays and the live run timeline all use the new tokens, type and components. Pustaka has a Foto | Kampanye switcher with upload as its primary action. Riwayat shows plain statuses ("Sedang dibuat", "Selesai", "Perlu dicek", "Ditolak", "Gagal", "Dibatalkan"). Every page keeps its loading, empty, error and demo view-only states.

**Why this priority**: The value remap already repaints these pages; this story finishes them so no page mixes Fluent and JagaRupa grammar.

**Independent Test**: Walk every seller route at 390 px and 1440 px, light and dark: no Fluent-only patterns (app bar, nav pill, hairline-only cards), loading shows skeletons, empty and error states render with one action, a demo session sees the view-only message on mutations, and Riwayat statuses use the plain labels and role colors.

**Acceptance Scenarios**:

1. **Given** Pustaka, **When** it renders, **Then** a Foto | Kampanye switcher is at the top and "Tambah foto" is the single primary (clay) action.
2. **Given** Riwayat with runs in every state, **When** it renders, **Then** each run shows a plain-language status chip: running in sand, finished and passed in teal tint, needs check in amber tint, refused or failed in crimson, cancelled in neutral.
3. **Given** any seller list page while loading, empty, failing or under a demo session, **When** it renders, **Then** it shows a skeleton, an empty state with one action, an error state with Coba lagi, or the demo view-only message respectively, all in the new style.
4. **Given** the live run timeline, **When** a run streams, **Then** steps, partials, quota waits and verdicts appear exactly as before (same events, same order), only restyled.

---

### User Story 5 - Login and public pages in the panel grammar (Priority: P2)

Before signing in, a seller sees a split page: on the left a clay panel with JagaRupa's promise and three demo product tiles clearly labelled "Demo", on the right a white form with email and password, Microsoft sign-in and demo login. On a phone the panel is compact above the form. No-access, offline, error and not-found pages use the same panel grammar with one action each; the public rating page (016) keeps its flow and uses the panel grammar for its intro, done and invalid-link screens.

**Why this priority**: The login is the first impression for judges and pilot sellers; it currently shows the MII template look.

**Independent Test**: Signed out, open `/login`, `/no-access`, `/offline`, a not-found URL, a forced error and `/rate/{token}` at 390 px and 1440 px in both themes; each shows the panel grammar, one action, and correct buttons for the enabled sign-in methods; no request is made to tenant data before sign-in.

**Acceptance Scenarios**:

1. **Given** password login, Microsoft sign-in and demo login are all enabled, **When** `/login` renders on desktop, **Then** a clay panel shows the promise and three demo product tiles labelled "Demo", and a white form shows email and password, "Masuk dengan Microsoft" and "Coba demo"; **Given** a method is disabled by its flag, **Then** its control is not shown.
2. **Given** a 390 px phone, **When** `/login` renders, **Then** a compact clay panel sits above the form and the primary sign-in button is at least 48 px tall.
3. **Given** `/no-access`, `/offline`, a not-found route or an error boundary, **When** it renders, **Then** it uses the panel grammar with exactly one primary action (for example Coba lagi, Kembali ke beranda, Masuk lagi); **Given** `/rate/{token}`, **Then** its intro, done and invalid-link screens use the panel grammar and the rating steps use the design language.
5. **Given** any public page, **When** it renders, **Then** a language toggle and a theme toggle are available without signing in.
4. **Given** the login page, **When** its demo tiles load, **Then** they are static images of the seeded demo tenant's products shipped with the app, and the page shows no testimonials, customer logos or metrics; MII appears only as a builder credit.

---

### User Story 6 - Ops console on the shared rail in dense mode (Priority: P3)

An MII operator opens `/ops` on a desktop and sees the same rail grammar as the seller app with a teal OPS tag, the existing destinations (health, eval, labels, studies, calibration, audit, traces), a KPI row and dense tables with tabular numbers.

**Why this priority**: Operators are a small, internal, desktop audience (PRODUCT.md secondary user); the value remap already makes the console usable.

**Independent Test**: As a platform operator, open every `/ops` route at 1440 px in both themes: rail with OPS tag, destinations unchanged, body text 14/20, table rows 36 px, numbers tabular, charts in the new palette with good in teal and bad in crimson.

**Acceptance Scenarios**:

1. **Given** a platform operator, **When** `/ops/health` renders, **Then** the espresso rail shows the JagaRupa mark with a teal OPS tag and the existing ops destinations in their current order.
2. **Given** an ops table, **When** it renders, **Then** rows are 36 px, numbers use tabular figures, and the KPI row uses the KPI ramp.
3. **Given** an ops chart, **When** it renders, **Then** series use the chart palette, good values are teal and bad values crimson, and clay never means bad.
4. **Given** an operator who also has a seller tenant, **When** the account menu opens, **Then** it offers a link back to the seller app; the seller account menu offers the ops link.

---

### User Story 7 - Fluent token names renamed to JagaRupa role names (Priority: P3)

After the repaint is verified, a maintainer runs a codemod that rewrites Fluent token and utility names (`neutral-bg1`, `neutral-fg3`, `neutral-stroke2`, `ease-fluent`, `appbar-*`, `nav-*`, ...) to JagaRupa role names (`surface`, `muted-foreground`, `line`, `ease-jr`, `rail-*`, ...) and removes dead Fluent tokens and utilities. Nothing looks different afterwards.

**Why this priority**: It removes a long-term source of confusion (Fluent names holding JagaRupa values) but has no user-visible effect, so it comes last and ships as its own change.

**Independent Test**: Run the codemod in dry-run mode (report only), then for real; run it a second time and see zero changes; grep finds zero Fluent token names in `app/`, `components/` and `lib/`; typecheck, lint and the smoke e2e pass; the reference screenshots before and after the codemod show no visual difference.

**Acceptance Scenarios**:

1. **Given** the codemod in dry-run mode, **When** it runs, **Then** it lists every file and replacement count and changes nothing.
2. **Given** a Fluent token name that is not in the rename map, **When** the codemod runs, **Then** it fails with the unmapped names and changes nothing.
3. **Given** the codemod has run, **When** it runs again, **Then** it reports zero replacements.
4. **Given** the renamed codebase, **When** the reference screens are captured, **Then** they match the pre-codemod captures.

---

### Edge Cases

- A seller opens an account route (`/app/account`, `/app/settings`, `/app/settings/engines`, `/app/rules`, `/app/account/audit/{id}`): no bottom destination is active; the avatar shows a selected state and the mobile header shows the page title.
- A seller opens `/app/studio?step=3` or `?step=9` directly: invalid steps fall back to step 1; a valid later step with missing required fields moves to the first incomplete step.
- A prefill (`fromRunId`, `revisionOf`, `styleRef`) refers to a product or style reference that no longer exists: the wizard lands on the step that owns the missing field and shows the existing notice.
- The seller has no Brand Kit yet: the Gaya step shows default presets as today and a link to set up the brand kit; Create is not blocked by the redesign.
- Fonts fail to load or load slowly (4G): text renders immediately in a metric-matched fallback and swaps without layout shift beyond the fallback adjustment.
- 320 px wide screens: the 5 bottom destinations still fit with labels; the center Buat control does not overlap neighbours.
- Long shop names and long Bahasa labels truncate with an ellipsis and keep a full name in the accessible label.
- Reduced motion is on: step slides and the 150 to 200 ms transitions are removed; state changes are instant.
- Demo session: mutations remain refused by the central demo policy and pages show the existing view-only message; the redesign adds no new mutation.
- A platform operator without a seller tenant signs in: they land on `/ops/health` as today; the ops account menu has no seller link.
- Notifications: the notification bell stays reachable in the mobile header and on the desktop rail; deep links from notifications still open their pages.
- Offline: the offline page renders from the service worker cache without network and offers one Coba lagi action.
- Dark theme on clay and teal blocks: blocks keep clay-500 and teal-500 fills with white text; the primary button uses clay-400 with espresso text.
- Selected list item: clay-50 fill with clay-700 text (clay-500 text on clay-50 is only 3.99:1 and is not allowed).

## Requirements *(mandatory)*

### Functional Requirements

**Design language: color, type, shape, states, motion, icons**

- **FR-001**: The UI MUST use the Terakota v2 light color roles:

  | Role | Value | Use |
  |---|---|---|
  | `clay-500` (primary) | `#C8502D` | Primary actions, Create, home header block, login panel |
  | `clay-600` / `clay-700` | `#B5451F` / `#9A3A1A` | Primary hover / pressed; text on clay tints |
  | `clay-50` / `clay-100` | `#FBEEE8` / `#F6D9CC` | Selected tint, avatar, subtle brand fill |
  | `teal-500` (secondary, positive) | `#0E7C7B` | Next-moment card, Guardian pass block, brand score, positive data |
  | `teal-600` | `#0B6968` | Teal hover |
  | `teal-tint` / `teal-fg` | `#D8F1EF` / `#0A4F4D` | Success chips |
  | `espresso` (ink) | `#1F1A17` | Text, secondary dark buttons, desktop rail |
  | `muted-foreground` | `#6E625A` | Secondary text |
  | `surface` | `#FFFFFF` | Cards, work surfaces, forms |
  | `canvas` | `#F7F3EF` | Page background behind cards |
  | `sand` | `#F4EEE8` | Wells, secondary buttons, chips |
  | `line` / `line-strong` | `#EFE6DD` / `#DCCFC4` | 1 px card borders / overlay borders |
  | `input` | `#A08F83` | Form control borders (3.11:1 on white) |
  | `amber-tint` / `amber-fg` | `#FDEBD9` / `#8A4A0B` | Warning ("Perlu dicek") |
  | `crimson` (danger) | `#B4232F` | Errors, refusals, blocked |
  | `scrim` | espresso mixed at 60% | Modal backdrop |

- **FR-002**: The dark theme MUST use canvas `#171311`, surface `#211B18`, raised `#2B2420`, line `#3A322D`, input `#7A6C62`, ink `#F3EBE4`, muted `#A89A90`, clay-400 `#E57A55` (primary fill with espresso text) and teal-400 `#3FB3B0` (positive text and data); clay and teal color blocks MUST keep clay-500 and teal-500 fills with white text.
- **FR-003**: Every text and background pair used by the UI MUST meet WCAG 2.2 AA (4.5:1 for body text, 3:1 for large text, focus indicators and input borders) in both themes. Text on clay-50 or clay-100 MUST use clay-700; clay-500 MUST NOT be used as body text on canvas or clay-50 (4.10:1 and 3.99:1).
- **FR-004**: Clay and teal MUST be used as whole color blocks (header block, verdict block, action cards, login panel, Create button, selected states) on white work surfaces; canvas MUST appear only behind cards; the UI MUST NOT scatter clay accents over a cream ground and MUST NOT use a serif display face (doc 20 U5).
- **FR-005**: The UI MUST stay pure flat: every shadow and elevation token resolves to none; no backdrop blur, gradients, glows, sheens, lift-on-hover or glass utilities are used; separation comes from fill and a 1 px line; floating overlays use surface plus a 1 px `line-strong` border; modal backdrops use `scrim`.
- **FR-006**: Charts MUST use `chart-1` clay, `chart-2` teal, `chart-3` espresso-500 `#5A4E46`, `chart-4` amber `#B7791F` (3.64:1 on white), `chart-5` dusty blue `#4F7CA8`, `chart-6` olive `#7A8B3A`; any further series tokens MUST come from the same families; good values MUST be teal and bad values crimson, and clay MUST NOT mean bad. Chart marks MUST reach 3:1 against the chart surface in each theme or carry a direct label or pattern; the dark theme uses lighter variants of the same families (espresso-500 becomes `#BFB2A7`) and MAY use lighter variants of the same families.
- **FR-007**: UI typography MUST use Bricolage Grotesque for display, headings and KPI numbers, Onest for UI, body, forms and tables, and JetBrains Mono for IDs, traces and hashes; all three MUST be bundled with the app at build time (no runtime request to a third-party font host), limited to the Latin subset, and shown with a metric-matched fallback while loading. Brand-kit fonts under `public/fonts` (used for generated images) are unaffected.
- **FR-008**: The type ramp MUST be: display 40/44 Bricolage 800 (-0.02em), title1 32/36 Bricolage 800, title2 24/28 Bricolage 700, title3 20/26 Bricolage 700, subtitle 16/22 Onest 600, body 15/22 Onest 400 (14/20 in dense mode), caption 12/16 Onest 500, KPI 22 to 40 Bricolage 800 with tabular figures. Existing ramp utilities (`text-caption`, `text-body`, `text-subtitle`, `text-title3`, `text-title2`, `text-title1`, `text-large-title`) MUST map to these values so existing markup picks them up.
- **FR-009**: Shapes MUST be: controls 12 px radius, cards 16 px, sheets 20 px top corners, chips and avatars fully rounded; interactive targets at least 44 px; primary buttons 48 px tall on mobile.
- **FR-010**: States MUST be: hover one step darker fill; pressed two steps darker; selected media a 3 px clay outline; selected list items clay-50 fill with clay-700 text; keyboard focus a 2 px clay outline with 2 px offset, visible on every surface; on clay and teal color blocks the focus outline MUST be white (inverse) because a clay outline is invisible on clay.
- **FR-011**: Motion MUST use 150 to 200 ms ease-out (`ease-jr`), MUST NOT include decorative animation, MAY slide wizard steps by 8 px, and MUST honor reduced motion by removing transitions.
- **FR-012**: Icons MUST be lucide at a 1.75 stroke; the UI MUST NOT use sparkle or "AI magic" icons or emoji as icons.
- **FR-013**: Phase 1 MUST remap values only: existing token and utility names keep working with Terakota v2 values so every existing screen repaints without markup changes; after phase 1 MII blue (`#037EC5` and its ramp) MUST NOT appear in rendered UI, theme color, manifest or icons.
- **FR-014**: Design-system primitives MUST be restyled to FR-001 to FR-012 without breaking their props: button and its variants, input, textarea, select and other form controls, card, badge and tag, tabs, dialog, alert dialog, drawer and sheet, popover, dropdown menu, tooltip, toast, message bar, stat card, table, stepper, empty state, error state and skeleton.
- **FR-015**: JagaRupa MUST have its own mark (a clay tile with the wordmark initial) used in the rail, mobile header, favicon, PWA icons (192, 512, maskable 512), manifest theme and background colors and the browser theme color for light and dark; MII MUST appear only as a builder credit.

**Seller shell and information architecture**

- **FR-016**: The seller app MUST have exactly five destinations in this order: Beranda (`/app`), Pustaka (`/app/library`), Buat (`/app/studio`, center, clay), Riwayat (`/app/runs`), Merek (`/app/brand`). English labels: Home, Library, Create, History, Brand; Bahasa labels: Beranda, Pustaka, Buat, Riwayat, Merek.
- **FR-017**: Active destination rules MUST be: Beranda only on exactly `/app`; Pustaka on `/app/library/*` and `/app/campaigns/*`; Buat on `/app/studio/*` and `/app/planner/*`; Riwayat on `/app/runs/*`; Merek on `/app/brand/*` and `/app/health/*`; account routes (`/app/account/*`, `/app/settings/*`, `/app/rules/*`) MUST activate no destination and mark the avatar as selected.
- **FR-018**: Below the medium breakpoint the shell MUST show a bottom bar with the five destinations (center Buat as a clay filled control, targets at least 44 px, safe-area aware) and a slim header with the page title, the demo badge when in a demo session, the notification bell and the avatar.
- **FR-019**: From the medium breakpoint the shell MUST show an espresso rail 232 px wide with the JagaRupa mark, a clay "Buat promo" button, Beranda, Pustaka, Riwayat and Merek, and at the bottom the command palette trigger, the notification bell and the account avatar; the bottom bar and the mobile header are hidden.
- **FR-020**: The account menu (from the avatar) MUST list Akun, Pengaturan toko, Mesin gambar, Aturan yang dicek, Catatan audit, Bahasa, Tema and Keluar, and Konsol ops only for platform operators; it MUST be operable by keyboard and screen reader and mark the current account route.
- **FR-021**: Merek pages MUST show brand tabs Kit (`/app/brand` and its sub-routes) and Kesehatan (`/app/health` and its sub-routes); brand health MUST no longer be listed in the account area (the Beranda health card still links to it).
- **FR-022**: Every seller URL that exists before this feature MUST stay valid with the same content and query parameters; no route is removed or renamed and no redirect is added; deep links from notifications, planner, campaign library, audit and result pages MUST keep working.
- **FR-023**: Fluent app-bar shell pieces that the new shell no longer uses (the Fluent app bar, sidebar, app-bar button and app-bar focus utility) MUST be removed.

**Studio wizard**

- **FR-024**: The Studio brief MUST be a 3-step wizard over one shared form state: (1) Produk: product picker grid from the library with a "Foto baru" upload shortcut; (2) Promo: goal and occasion chips, promo type, prices and period, channels; (3) Gaya: style preset cards, an "Opsi lain" sheet with details and claims, display options, style references, languages and image engine, the pre-check verdict and the credit estimate inline, and a sticky Buat promo action.
- **FR-025**: When no prefill sets channels, step 2 MUST preselect Shopee and WA Status if both are offered by the campaign options; the brand default preset MUST be preselected on step 3; all other defaults stay as today.
- **FR-026**: For the same inputs the wizard MUST send a request identical to the previous one-page form (same CampaignBrief v1 fields and values, same Server Action, same prefill fields `fromRunId`, `revisionOf`, `styleReferenceAssetIds`); no API contract changes.
- **FR-027**: The current step MUST be reflected in the URL (`?step=1|2|3`) so browser back and forward move between steps without losing entered values; invalid step values MUST fall back to step 1.
- **FR-028**: The seller MUST NOT advance past a step whose required fields are invalid; opening a later step whose earlier required fields are missing MUST move to the first incomplete step.
- **FR-029**: Prefill routes (`fromRunId`, `revisionOf`, `styleRef`) MUST open the first step with missing required fields, or step 3 when the prefilled brief is complete.
- **FR-030**: Client validation errors and server refusals that name a field MUST move the wizard to the step that owns the field, focus it, show the existing message and mark that step with an error state in the step indicator.
- **FR-031**: The Buat promo action MUST be disabled under exactly the same conditions as today (missing estimate, unconfirmed MAJOR findings, BLOCKER findings, pending submission), and refusal banners behave as today.
- **FR-032**: The "Foto baru" shortcut MUST open the library upload and, after upload, bring the seller back to Studio step 1 (keeping the Studio query parameters) with the product list refreshed; the return target is limited to Studio paths.
- **FR-033**: Step 2 MUST offer a "Pakai rencana" link that opens the planner (`/app/planner`).
- **FR-034**: The wizard MUST NOT offer a free prompt box; the "Opsi lain" sheet MUST show how many options differ from defaults.

**Beranda and result**

- **FR-035**: Beranda MUST open with a clay header block holding a greeting with the shop name, the credit balance and the brand score; the brand score MUST stream independently with a skeleton so the page never waits for brand health.
- **FR-036**: Beranda MUST show a teal next-moment card from the planner, a "Lanjutkan" item for the latest running run or result awaiting the seller's check, recent results and the self-test launcher, all from data the page already loads today or from existing Server Actions.
- **FR-037**: For a tenant with no product photos, no Brand Kit and no runs, Beranda MUST show a 3-item checklist (upload photos, set up brand kit, first promo) with done marks derived from existing data; the checklist MUST disappear when all three are done.
- **FR-038**: A campaign result MUST lead with a full-width verdict block: teal "Aman dibagikan" for pass, amber "Perlu dicek" for review, crimson "Ditolak" for refused or blocked, stating the number of checks passed and, when not passing, the rule ids and fix hints in plain language, from the existing Guardian data.
- **FR-039**: Below the verdict the result MUST show large candidates and a sticky action bar with Share to WhatsApp (espresso) and Download pack (sand); export rules stay unchanged (blocked assets cannot be exported; the seller's download, ZIP or share is recorded as her approval).
- **FR-040**: The live run timeline MUST keep its behavior (same events, order, resume, quota waits, verdicts) and only change appearance.

**Remaining seller surfaces**

- **FR-041**: All other seller routes (library, products, upload, asset detail, campaign library, runs and run detail, brand kit setup, review, regulated and history, health with rules and safety, planner pages, account, audit records, settings, engines, rules, Studio replays and run pages) MUST use the design language and shared components.
- **FR-042**: Pustaka MUST show a Foto | Kampanye switcher and "Tambah foto" as its single primary action.
- **FR-043**: Riwayat MUST show plain-language status chips: running (sand), finished or passed (teal tint), needs check (amber tint), refused or failed (crimson), cancelled (neutral).
- **FR-044**: Every restyled page MUST keep its loading (skeleton), empty (one action), error (retry) and demo view-only (403) states, and the wizard MUST keep server validation messages mapped to fields.

**Login and public pages**

- **FR-045**: `/login` MUST use a split layout: a clay panel with the JagaRupa promise and three demo product tiles labelled "Demo", and a white form with email and password, Microsoft sign-in and demo login, each shown only when its flag enables it; on mobile a compact panel stacks above the form.
- **FR-046**: The login demo tiles MUST be static images of the seeded demo tenant's products shipped with the app (no tenant data request before sign-in); public pages MUST NOT show testimonials, customer logos or metrics.
- **FR-047**: No-access, offline, error, global error and not-found pages MUST use the panel grammar with exactly one primary action each; the public rating page MUST use the panel grammar for its intro, done and invalid-link screens and the design language for its rating steps; every public page MUST offer the language and theme toggles without sign-in.

**Ops console**

- **FR-048**: The ops console MUST use the shared rail grammar with a teal OPS tag and the existing ops destinations unchanged; operators who also have a seller tenant MUST get a link back to the seller app in the account menu.
- **FR-049**: The ops console MUST use dense mode: body 14/20, table rows 36 px, tabular figures, and a KPI row built from the stat card.
- **FR-050**: Ops charts and tables MUST use the chart palette and status roles of FR-006 and FR-043.

**Cross-cutting**

- **FR-051**: Every new or changed string (navigation, account menu, wizard steps, Beranda, verdict, login panel, brand tabs, ops tag) MUST exist in `messages/en.json` and `messages/id.json`; English stays the default UI language and Bahasa stays fully supported.
- **FR-052**: All surfaces MUST meet WCAG 2.2 AA: contrast per FR-003, targets at least 44 px, visible keyboard focus, reduced motion respected, and keyboard operation of the rail, bottom bar, account menu, brand tabs and wizard steps.
- **FR-053**: Light, dark and system themes MUST be supported on every surface; the theme choice moves into the account menu.
- **FR-054**: No em dash character may appear in code, comments, docs, commit messages or UI copy.
- **FR-055**: The feature MUST NOT change the backend, API contracts, Server Action signatures or network calls of any page, nor the styling of generated images or brand kits.

**Governance and documentation**

- **FR-056**: Constitution v2.4.0 (VII and XII reference the JagaRupa design language), `PRODUCT.md` at the repo root and doc 20 section 1.3 (U5) MUST be committed with this feature; `.agent/docs/brand-guidelines.md` MUST be rewritten; the design paragraphs of `AGENTS.md`, `CLAUDE.md` and `GEMINI.md` and the Fluent mentions in `.agent/docs/` MUST be updated; `DESIGN.md` MUST be generated at the end.

**Token rename codemod**

- **FR-057**: A codemod MUST rename Fluent token and utility names to JagaRupa role names according to the rename map in `contracts/design-tokens.md`; it MUST support a dry run that reports files and counts, MUST be idempotent, and MUST fail without writing when it finds a Fluent name that the map does not cover. It MUST ship as a separate change after the repaint is verified.
- **FR-058**: After the codemod, `app/`, `components/` and `lib/` MUST contain zero Fluent token names from the map, dead Fluent tokens and utilities MUST be removed, and the reference screens MUST show no visual difference.

**Verification**

- **FR-059**: Typecheck, lint, i18n parity, em dash check, seller bundle check, unit tests (including a wizard payload parity test) and the local e2e smoke suite (with `e2e/nav.spec.ts`, theme and any planner, brand or library specs touched by the IA moves updated) MUST pass.
- **FR-060**: The changed UI MUST pass one impeccable `detect` review and a light and dark contrast spot check, and a reference screenshot set (390 px and 1440 px, light and dark) of Beranda, Studio steps 1 to 3, result, Pustaka, Merek, login and ops health MUST be captured for review.

### Key Entities

- **Design token (role)**: a named color, type, radius, motion or state value with a light value, a dark value and a role; in phase 1 addressed by its Fluent name, in phase 2 by its role name.
- **Rename map entry**: a pair of an old Fluent token or utility name and its JagaRupa role name (or "remove"), applied by the codemod.
- **Seller destination**: id, route, label key, icon and the extra route prefixes that mark it active.
- **Account menu entry**: id, route or action, label key and visibility rule (for example platform operators only).
- **Brand tab**: id (Kit, Kesehatan), route prefix and label key.
- **Studio step**: index (1 to 3), label key and the brief fields it owns.
- **Brief form state**: the single client state of the wizard from which the unchanged CampaignBrief request is built.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: 100% of seller, public and ops routes render with the JagaRupa design language in light and dark themes, and 0 rendered pages, icons, manifests or theme colors contain MII blue.
- **SC-002**: 100% of the text and background role pairs listed in `contracts/design-tokens.md` meet WCAG 2.2 AA in both themes.
- **SC-003**: A seller with a ready product and brand kit goes from Beranda to a started campaign with default choices in at most 5 taps on a 390 px phone.
- **SC-004**: For 100% of the fixture briefs (no prefill, `fromRunId`, `revisionOf`, `styleRef`, promo with prices, claims, style references, non-default languages and engine) the wizard request equals the previous form request.
- **SC-005**: 100% of seller routes that existed before the feature still return a page with an h1 and no console errors.
- **SC-006**: 0 uses of shadow, backdrop blur, gradient, glow, sheen, lift or glass utilities and 0 sparkle or emoji icons remain in changed UI code.
- **SC-007**: 100% i18n key parity between English and Bahasa and 0 em dashes in the changed files.
- **SC-008**: 100% of interactive targets on seller surfaces measured at 390 px are at least 44 px, and primary buttons are 48 px.
- **SC-009**: The seller bundle check stays green and the UI loads at most 3 font families, Latin subset only.
- **SC-010**: After the codemod, 0 Fluent token names from the rename map remain in `app/`, `components/` and `lib/`, a second codemod run makes 0 changes, and the reference screens show no visual difference.
- **SC-011**: 0 files change under `services/` and in API contracts (`contracts/`) for this feature.
- **SC-012**: In a hallway test with at least 5 people unfamiliar with JagaRupa, at least 4 find "create a promo", "see past results" and "change language" without help on a phone.

## Assumptions

- The mobile header shows the notification bell next to the avatar (design.md lists only title and avatar) because in-app notifications (010, 014 reminders) must stay one tap away; on desktop the bell and the command palette trigger sit at the bottom of the rail above the avatar.
- Language and theme toggles move from the header into the account menu.
- Form controls use a dedicated `input` border role (`#A08F83` light, `#7A6C62` dark) because design.md's `line-strong` `#DCCFC4` is only 1.53:1 on white, below the 3:1 non-text minimum for control boundaries; `line-strong` stays for overlay borders.
- Seller surfaces use body 15/22 at all widths; dense 14/20 applies to the ops console only.
- The English label for Riwayat is "History"; the desktop rail button reads "Create promo" / "Buat promo".
- The Studio "goal" field (not named in design.md section 4.1) belongs to step 2 Promo together with the occasion chips.
- The Studio prefill routes are `fromRunId`, `revisionOf` and `styleRef`; there is no Studio planner handoff route today, so "planner handoff" in design.md is covered by the step 2 "Pakai rencana" link and no new query parameter is added.
- `/app/planner/*` marks Buat as active, consistent with the current navigation.
- Chart series tokens beyond six (`chart-7`, `chart-8`) stay as extensions in the same families.
- The pure brief state functions (initial state, payload builder, step mapping) live in `lib/campaign/` so the payload parity test runs with the existing unit test runner; the `use-brief-form` hook and step components live in `components/campaign/brief/` as design.md states.
- Login demo tiles are static, optimized copies of seeded demo product photos committed with the app.
- Reference screenshots are captured against a local production build or `dev` with the demo session (read-only, no image runs) and attached to the PR, not committed.
- "No new network calls" (design.md section 7) means no new API endpoints or contract changes; Beranda may call existing Server Actions (library count, brand kit status) for the new-seller checklist.

## Out of Scope

- Backend, FastAPI, Cosmos, API contracts, Server Action signatures and SSE event shapes.
- Styling of generated images, brand kits, Composer templates and brand-kit fonts.
- New product features, new routes, redirects or URL changes.
- Copy rewrites beyond the new navigation, wizard step, Beranda, verdict, login panel, brand tab and ops tag strings.
- A marketing landing page, illustration set or custom icon set.
- Studio planner handoff via a new query parameter.
- Any banking, enterprise, tier or multi-step approval UI (hard-removed by constitution v2.0.0).
