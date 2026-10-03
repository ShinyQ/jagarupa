# Research: JagaRupa Design Language and UX Revamp

Phase 0 output for `017-jagarupa-design-language`. All design decisions come from `design.md` (approved 2026-10-03); this file records how they are realized in the existing Next.js 16 + Tailwind v4 codebase and resolves the gaps found while planning. No NEEDS CLARIFICATION items remain.

## R1. Token migration in two phases

- **Decision**: Phase 1 rewrites only the values in `app/globals.css` `:root` and `.dark` (HSL triplets and full colors) to Terakota v2, keeping every variable, `@theme inline` color and utility name. Phase 2 (US7) is a separate change that runs `scripts/codemods/rename-tokens.ts` to rename names using the map in `contracts/design-tokens.md`.
- **Rationale**: About 2,700 class usages across about 300 files reference Fluent names (`neutral-fg*` 1,297 hits, `neutral-stroke*` 385, `status-*` 297, `neutral-bg*` 144, `subtle-*` 144, `tone-*` 135, `ease-fluent` 71). A value remap repaints all of them at once with a reviewable diff of one file; the rename is then purely mechanical and verifiable by grep and screenshots.
- **Alternatives considered**: Rename and repaint together (one unreviewable diff mixing visual and mechanical changes, hard to bisect); keep Fluent names forever (permanent confusion between names and values, conflicts with constitution VII wording).

## R2. Fonts

- **Decision**: Load `Bricolage_Grotesque`, `Onest` and `JetBrains_Mono` from `next/font/google` in `app/layout.tsx` as variable fonts, `subsets: ["latin"]`, `display: "swap"`, `adjustFontFallback` on, exposed as `--font-display`, `--font-sans` and `--font-mono` and mapped in the `@theme inline` block. Geist Mono and the Segoe UI system stack are dropped.
- **Rationale**: `next/font` downloads the files at build time and serves them from the app origin, so there is no runtime request to Google (no data leaves, CSP unchanged) and fallback metrics avoid layout shift on 4G. All three faces are OFL.
- **Alternatives considered**: Self-host files under `public/fonts` (manual subsetting and preload; `public/fonts` is reserved for brand-kit fonts used by the Composer); system stack only (loses the identity).

## R3. Type ramp utilities

- **Decision**: Keep the existing ramp utilities (`text-caption|body|subtitle|title3|title2|title1|large-title`) and remap them to the design.md 2.4 sizes, weights and faces; headings (`title*`, `large-title`, `kpi`) use `--font-display`. Add a `text-display` alias (40/44) and a `kpi` utility with `font-variant-numeric: tabular-nums`. Dense mode is a `.density-compact` class on the ops root that switches `text-body` to 14/20 and table row height to 36 px.
- **Rationale**: Existing markup picks up the new ramp without edits (FR-008); one class switches density for ops (FR-049).
- **Alternatives considered**: New utility names now (doubles the rename work); a separate ops stylesheet (drift risk).

## R4. Shell and navigation model

- **Decision**: `lib/nav/seller-menu.ts` exports a new `SELLER_MENU` with ids `home`, `library`, `studio`, `runs`, `brand` (label keys `home`, `library`, `create`, `runs`, `brand`; `common.nav.runs` now reads History / Riwayat and `common.nav.studio` stays the rail button label), the active rules of `contracts/seller-nav.md`, an `ACCOUNT_MENU` list and `isAccountRoute()`. A shared `components/layout/rail.tsx` renders the desktop rail for seller and ops; `components/seller/bottom-nav.tsx` renders the bar with a center Create; `components/seller/account-menu.tsx` renders the avatar menu with `components/ui/dropdown-menu.tsx`. Brand tabs live in `lib/nav/brand-tabs.ts` and `components/brand/brand-tabs.tsx`, mounted by new `layout.tsx` files under `app/(seller)/app/brand/` and `app/(seller)/app/health/` (layouts add no URL segment).
- **Rationale**: One source of nav truth for bottom bar, rail and e2e; URLs untouched (FR-022).
- **Alternatives considered**: Moving health under `/app/brand/health` (breaks deep links, needs redirects, contradicts design.md 3.1).

## R5. Studio wizard architecture

- **Decision**: Extract the pure parts of `components/campaign/brief-form-umkm.tsx` (`initialState`, `buildBrief`, promo field rules, date helpers) into `lib/campaign/brief-payload.ts` (state, payload builder, field errors) and add `lib/campaign/brief-steps.ts` with `BRIEF_FIELD_STEP` (field to step), `firstIncompleteStep(state)` and `stepForField(field)`. A client hook `components/campaign/brief/use-brief-form.ts` owns state, estimate and pre-check debouncing, submission through the unchanged `startCampaignRun` Server Action and refusal mapping. `components/campaign/brief/brief-wizard.tsx` renders the stepper, reads and writes `?step=` with `router.push(..., { scroll: false })` and guards steps; `step-product.tsx`, `step-promo.tsx`, `step-style.tsx` and `more-options-sheet.tsx` render fields by reusing the existing pickers (`product-picker`, `channel-picker`, `preset-picker`, `claims-field`, `regulated-toggles`, `brief/style-references`, `precheck-panel`, `estimate-bar`).
- **Rationale**: One state and one payload builder guarantee FR-026; the pure builder is unit-testable with the existing `bun test ./lib` runner; `router.push` gives working browser back (FR-027).
- **Alternatives considered**: Three separate forms with merged state (payload drift risk); `router.replace` (back button would leave Studio); keep the builder inside `components/` (not covered by `test:unit`).

## R6. Payload parity proof

- **Decision**: Before refactoring, record the current `buildBrief` output for fixture inputs (no prefill, `fromRunId`, `revisionOf`, `styleRef` with pins, promo with prices and period, claims and halal toggles, non-default languages and engine) in `lib/campaign/__fixtures__/brief-payloads.json`; `lib/campaign/brief-payload.test.ts` asserts the extracted builder reproduces them exactly, plus step-routing cases.
- **Rationale**: Proves "identical request" without image runs or Azure (constitution XIII, minimal tests).
- **Alternatives considered**: Playwright request interception on `dev` (costs runs and does not cover all prefill variants).

## R7. Beranda data

- **Decision**: Beranda keeps its current loads (`getTenantContext`, `getCredits`, `listRuns`, the health card section in Suspense, the planner entry card). The brand score in the clay header streams in its own Suspense boundary by reusing `getSellerHealthCard` (`lib/actions/health/get-seller-card.ts`, already used by `SellerHealthCardSection`). The new-seller checklist reuses `listLibraryAssets` (`lib/actions/library/assets.actions.ts`, first page only) and `getBrand` (`lib/actions/brand/brand.actions.ts`) plus the runs already loaded. No new endpoint.
- **Rationale**: Design.md 4.3 and 7 (server-rendered, no new network contracts); the page never waits for health.
- **Alternatives considered**: A new aggregated "home" endpoint (backend change, out of scope).

## R8. Verdict block mapping

- **Decision**: `components/campaign/verdict-block.tsx` maps the existing Guardian outcome on the result to three tones: pass (teal block, white text), review or borderline (amber tint, amber-fg text), refused or blocked (crimson block, white text). The "N of M checks passed" sentence and the rule ids and fix hints come from the findings already passed to `result-view.tsx`.
- **Rationale**: Plain-language proof (PRODUCT.md principle 2) with no new data.
- **Alternatives considered**: Score-first display (numbers without meaning for low-skill sellers).

## R9. Contrast corrections found while planning

- **Decision**: (a) selected list text on clay-50 uses clay-700 (6.18:1) because clay-500 is 3.99:1; (b) form control borders use an `input` role `#A08F83` (3.11:1) in light and `#7A6C62` (3.36:1) in dark because `line-strong` `#DCCFC4` is 1.53:1; (c) focus on clay and teal blocks uses a white outline; (d) chart marks below 3:1 (amber 2.44:1 on white, espresso-500 2.12:1 on dark surface) get direct labels or lighter dark-theme variants.
- **Rationale**: FR-003 and FR-052 (WCAG 2.2 AA, 1.4.3 and 1.4.11).
- **Alternatives considered**: Accept design.md values as is (fails AA for controls and selected states).

## R10. Codemod

- **Decision**: `scripts/codemods/rename-tokens.ts`, run with `bun scripts/codemods/rename-tokens.ts [--dry-run]`, walks `app/`, `components/`, `lib/` and `app/globals.css`, applies the ordered rename map with token-boundary regexes across Tailwind prefixes (`bg-`, `text-`, `border-`, `ring-`, `outline-`, `fill-`, `stroke-`, `divide-`, `placeholder-`, `from-`, `to-`, `via-`, variants and opacity suffixes) and CSS custom properties (`--x`, `--color-x`, `var(--x)`), refuses to write when a known Fluent prefix remains unmapped or a "remove" entry still has usages, prints a per-file report and is idempotent. Merge entries (for example `neutral-fg1` to `foreground`) are only valid when phase 1 already gives both names the same value; the script checks this in `app/globals.css` first.
- **Rationale**: FR-057 and FR-058; mechanical, reviewable, repeatable.
- **Alternatives considered**: Manual find and replace (error-prone at about 2,700 hits); a jscodeshift AST transform (class names live in strings and template literals, regex on token boundaries is simpler and complete here).

## R11. Visual verification

- **Decision**: A Playwright spec `e2e/visual/screens.spec.ts` tagged `@visual` and skipped unless `VISUAL=1` captures the reference set (Beranda, Studio steps 1 to 3, result, Pustaka, Merek, login, ops health) at 390 px and 1440 px in light and dark into `test-results/017-visual/` (gitignored). It runs before the repaint (baseline), after US6, and before and after the codemod. Impeccable `detect` runs once over the changed UI.
- **Rationale**: FR-060 and SC-010 with no committed binaries and no image runs.
- **Alternatives considered**: Committed snapshot tests (flaky across fonts and platforms, large binaries).

## R12. Brand mark and icons

- **Decision**: `components/seller/brand-mark.tsx` renders a clay tile with the wordmark initial "J" in Bricolage Grotesque 800 (plus a wordmark variant); `scripts/generate-icons.mjs` regenerates `public/icons/{icon-192,icon-512,maskable-512}.png`; `lib/config/constants.ts` `themeColor` becomes `#C8502D`; `app/layout.tsx` sets a light and dark `themeColor` in the viewport export; `app/manifest.ts` sets theme and background colors.
- **Rationale**: FR-015 and FR-013 (no MII blue anywhere).
- **Alternatives considered**: Keep the MII-derived mark (contradicts PRODUCT.md brand commitments).
