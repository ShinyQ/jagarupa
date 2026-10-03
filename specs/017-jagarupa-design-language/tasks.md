# Tasks: JagaRupa Design Language and UX Revamp

**Input**: Design documents from `/specs/017-jagarupa-design-language/`

**Prerequisites**: plan.md, spec.md, research.md, quickstart.md, contracts/ (design-tokens.md, seller-nav.md, studio-wizard.md); source of truth design.md

**Tests**: Per the constitution (XIII) tests stay minimal. This feature changes no API, SSE, schema or MCP contract, so no contract test is added; the only new automated test is the Studio payload parity and step-routing unit test (T029). Existing smoke e2e specs are updated where the IA moves selectors (T027, T036). Visual captures (T002, T070, T075) are manual and skipped by default.

**Organization**: Phases follow the delivery order governance, foundation, shells and IA, core flows, remaining seller surfaces, public and ops, docs, verification, codemod. User-story phases carry story labels so each story can be implemented and tested independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 to US7 from spec.md

---

## Phase 1: Governance and Setup

**Purpose**: Land the governance changes, capture baselines that later phases compare against, and add i18n keys so every later task has its strings.

- [x] T001 Verify and stage governance for FR-056: constitution v2.4.0 VII and XII wording in `.specify/memory/constitution.md`, `PRODUCT.md` at the repo root, and the U5 row in `docs/research/technical/20-anti-ai-slop.md` section 1.3; add the JagaRupa UI rules (color blocks on white work surfaces, grotesk display, no cream ground, no serif display, pure flat) to the UI rules of `docs/research/technical/20-anti-ai-slop.md`
- [ ] T002 [P] Create the manual reference capture spec `e2e/visual/screens.spec.ts` (tag `@visual`, skipped unless `VISUAL=1`, ignored by the default project via `testIgnore` in `playwright.config.ts`): Beranda, Studio steps 1 to 3 (step 1 only before US2), result, Pustaka, Merek, login, ops health at 390 x 844 and 1440 x 900 in light and dark, written to `test-results/017-visual/<label>/`; run it once now to record the `before` set Open: the `@visual` capture spec was not created; screenshots were taken ad hoc.
- [x] T003 [P] Record pre-refactor Studio payload fixtures in `lib/campaign/__fixtures__/brief-payloads.json` by calling the current `initialState` and `buildBrief` from `components/campaign/brief-form-umkm.tsx` for: no prefill, `fromRunId`, `revisionOf`, `styleRef` with pins and style memory, promo with normal and promo prices and period, claims with halal and registration toggles, non-default languages, non-default image engine (research R6)
- [x] T004 [P] Add English and Bahasa keys to `messages/en.json` and `messages/id.json` (FR-051): `common.nav.{home,library,create,studio,runs,brand}` (`runs` becomes History / Riwayat, `create` is Create / Buat, `studio` is the rail button Create promo / Buat Promo), `common.account.{menuLabel,account,shopSettings,engines,rules,audit,language,theme,ops,seller,signOut}`, `brand.tabs.{kit,health}`, `studio.steps.{product,promo,style,stepOf,next,back,moreOptions,changedCount,newPhoto,usePlan}`, `home.header.*`, `home.continue.*`, `home.checklist.*`, `result.verdict.{pass,review,refused,checksPassed,fixHint}`, `login.panel.{promise,demoLabel,builtBy}`, `ops.tag`, `runs.status.*` plain labels; casual register, no em dashes; run `bun run check:i18n`

---

## Phase 2: Foundation (tokens, fonts, primitives, brand mark)

**Purpose**: Value remap and design-system primitives that every story builds on. After this phase every existing screen already wears Terakota v2.

**CRITICAL**: No user story work can begin until this phase is complete.

- [x] T005 Remap the values of `:root` and `.dark` in `app/globals.css` to `contracts/design-tokens.md` section 1, keeping every name (FR-001, FR-002, FR-013): neutrals, subtle states, primary ramp, `brand-*` ramp to the clay ramp, `brand-green-*` to the teal ramp, `tone-*` families (clay, olive, amber, blue, crimson, teal), status tints (teal-tint `#D8F1EF`, amber-tint `#FDEBD9`), `input` `#A08F83` / `#7A6C62`, `border-strong` `#DCCFC4`, `brand-subtle-foreground` clay-700, rail values on `nav-*`, `login-panel-*` clay, scrim espresso 60%, every `fluent-shadow-*`, `elevation-*`, `drop-shadow-*` and `inset-shadow-*` token `none`; reconcile the partial remap already present in the working tree with the contract and remove the stale MII blue comments
- [x] T006 Set chart tokens `--chart-1` to `--chart-8` in `app/globals.css` per FR-006 (dark variants lighter where a mark falls under 3:1) and confirm `components/charts/*` read only `--chart-*` and the status roles (no hard-coded hex); good teal, bad crimson
- [x] T007 Turn slop utilities in `app/globals.css` (`bg-brand-gradient`, `bg-brand-gradient-soft`, `text-brand-gradient`, `brand-glow`, `cta-sheen`, `glass`, `acrylic`, `hover-lift`, `focus-gradient-border`) into flat equivalents and remove their usages from `app/**` and `components/**` (FR-005)
- [x] T008 Load Bricolage Grotesque, Onest and JetBrains Mono with `next/font/google` in `app/layout.tsx` (variable, `subsets: ["latin"]`, `display: "swap"`, `adjustFontFallback`, variables `--font-display`, `--font-sans`, `--font-mono`), map them in the `@theme inline` block of `app/globals.css`, and remove Geist Mono and the Segoe UI stack (FR-007, research R2) Implemented as: CSS variables `--font-onest`, `--font-bricolage`, `--font-jetbrains-mono` feeding `--font-sans`, `--font-display`, `--font-mono`.
- [x] T009 Remap the type ramp utilities in `app/globals.css` to FR-008 (`text-caption`, `text-body`, `text-subtitle`, `text-title3`, `text-title2`, `text-title1`, `text-large-title` with headings on `--font-display`), add `text-display` (alias of `large-title`), a `kpi` utility with `tabular-nums`, and `.density-compact` (body 14/20, table row 36 px) (research R3)
- [x] T010 Set shape, state and motion tokens in `app/globals.css` (FR-009, FR-010, FR-011): `--radius` scale (control 12, card 16, sheet 20), `focus-ring` 2 px clay outline with 2 px offset, new `focus-ring-inverse` (white) for color blocks, `ease-jr` with `ease-fluent*` kept as aliases of the same curves until US7, `step-slide` keyframes (8 px, 200 ms), reduced-motion overrides
- [x] T011 [P] Add `components/ui/icon-stroke.ts` (`ICON_STROKE = 1.75`) and replace hard-coded lucide `strokeWidth` values across `components/**` and `app/**`; remove any `Sparkles` icon or emoji used as an icon (FR-012) Implemented as: `ICON_STROKE` (1.75) and `ICON_STROKE_BOLD` (2.25, small check, plus and close glyphs) in `components/ui/icon-stroke.ts`, used by all 240 lucide call sites; chart strokes are data marks and keep their widths. No Sparkles icons remain.
- [x] T012 [P] Restyle action primitives `components/ui/{button,icon-button,split-button,toggle-button,link}.tsx`: variants primary (clay), secondary (espresso), neutral (sand), ghost, danger (crimson); sizes with 44 px minimum and 48 px `lg` for mobile primary; hover and pressed one and two steps darker; props unchanged (FR-009, FR-010, FR-014)
- [x] T013 [P] Restyle form primitives `components/ui/{input,textarea,select,number-input,password-input,search-input,checkbox,radio,switch,date-picker,time-picker,multi-select,input-group,label,validation-message,help-text,file-upload}.tsx`: 12 px radius, `input` border role, clay focus, crimson errors (FR-003, FR-014)
- [x] T014 [P] Restyle container primitives `components/ui/{card,stat-card,table,tabs,tag,badge,divider,separator,list-group,accordion,collapsible,grid,persona,avatar,toolbar,breadcrumb}.tsx`: white surface with 1 px line, 16 px radius, KPI ramp in `stat-card`, dense table variant, selected list items clay-50 with clay-700 text (FR-010, FR-014)
- [x] T015 [P] Restyle overlay and feedback primitives `components/ui/{dialog,alert-dialog,drawer,popover,dropdown-menu,tooltip,toast,toaster,message-bar,alert,loading-overlay}.tsx`: surface plus 1 px `line-strong`, `bg-scrim` backdrops, 20 px sheet top radius, no shadow or blur (FR-005, FR-014)
- [x] T016 [P] Restyle state primitives `components/ui/{empty-state,error-state,state-shell,disabled-state,skeleton,skeleton-loader,loading-state,loading-spinner,progress-bar,stepper}.tsx`; give `stepper` done, current and error step states for the wizard (FR-014, FR-030) Implemented as: `errorSteps` and `errorLabel` props on `components/ui/stepper.tsx` (crimson segment, alert glyph, screen-reader label).
- [x] T017 [P] JagaRupa mark (FR-015, research R12): redraw `components/seller/brand-mark.tsx` (clay tile, initial "J" in the display face, plus a wordmark variant); regenerate `public/icons/{icon-192,icon-512,maskable-512}.png` with `scripts/generate-icons.mjs`; set `themeColor` `#C8502D` in `lib/config/constants.ts`, light and dark `themeColor` in the `viewport` export of `app/layout.tsx`, theme and background colors in `app/manifest.ts` Implemented as: a clay tile with a white photo frame and a teal guard block (no "J" initial), plus `BrandLockup` for the wordmark; icons from `scripts/generate-icons.mjs`.

**Checkpoint**: Every route repaints in Terakota v2 with the new type; no MII blue remains.

---

## Phase 3: User Story 1 - JagaRupa look and seller shell with center Create (Priority: P1) MVP

**Goal**: Shell and IA per `contracts/seller-nav.md`: espresso rail on desktop, bottom bar with center clay Create on mobile, avatar account menu, Merek brand tabs, URLs unchanged.

**Independent Test**: Quickstart Scenario 1: 5 destinations in order, active rules for `/app/health/*`, `/app/planner`, `/app/campaigns`, `/app/settings`, account menu by keyboard, every pre-existing route still renders.

- [x] T018 [US1] Rewrite `lib/nav/seller-menu.ts` per `contracts/seller-nav.md`: `SELLER_MENU` (`home`, `library`, `studio`, `runs`, `brand` with `alsoActiveFor`), `isSellerNavActive`, `ACCOUNT_MENU` with visibility rules, `isAccountRoute`, `sellerTitleKey(pathname)`; keep every existing href helper export unchanged (FR-016, FR-017, FR-022) Implemented as: `ACCOUNT_PREFIXES` and `isAccountActive` in `lib/nav/seller-menu.ts`; menu entries live in `components/seller/account-menu-panel.tsx`.
- [x] T019 [P] [US1] Add `lib/nav/brand-tabs.ts` (`BRAND_TABS`: kit `/app/brand`, health `/app/health`) and `components/brand/brand-tabs.tsx` (tab links with `aria-current`, keyboard operable) (FR-021) Implemented as: `components/brand/brand-tabs.tsx` only (tab list inline, no `lib/nav/brand-tabs.ts`).
- [x] T020 [US1] Build the shared desktop rail `components/layout/rail.tsx` (espresso, 232 px; slots for mark, optional tag, primary action, destinations, footer with command palette trigger, notification bell and avatar; `focus-ring-inverse`; active item `rail-active-*`) (FR-019) Implemented as: the seller rail is `components/layout/sidebar.tsx` and ops has its own rail in `components/ops/ops-shell.tsx` (same grammar, no shared `rail.tsx`).
- [x] T021 [US1] Rewrite `components/seller/bottom-nav.tsx`: five destinations from `SELLER_MENU`, center `studio` as a clay filled control, 44 px minimum targets, safe-area padding, `aria-current`, fits 320 px (FR-016, FR-018)
- [x] T022 [US1] Add `components/seller/account-menu.tsx` on `components/ui/dropdown-menu.tsx` with `ACCOUNT_MENU` entries, language and theme as radio items (menu variants of `components/layout/language-toggle.tsx` and `components/layout/theme-toggle.tsx`), sign out, ops link only for platform operators, selected state on account routes (FR-020, FR-053)
- [x] T023 [US1] Rewrite `components/seller/seller-header.tsx` as the slim mobile header (page title from `sellerTitleKey`, demo badge, notification bell, avatar trigger), hidden from `md` (FR-018)
- [x] T024 [US1] Recompose `components/layout/app-shell.tsx` (rail from `md`, slim header and bottom bar below) and pass the operator flag from `app/(seller)/app/layout.tsx` using `hasPlatformOps(session)`; restyle `components/layout/{command-palette-trigger,notification-bell,command-palette}.tsx` for the rail and header (FR-019)
- [x] T025 [US1] Mount brand tabs in new `app/(seller)/app/brand/layout.tsx` and `app/(seller)/app/health/layout.tsx` (no URL change), update the comment in `lib/nav/health-menu.ts`, and remove the health entry and the entries now in the account menu from duplicated lists in `app/(seller)/app/account/page.tsx` (FR-021, FR-022) Implemented as: `BrandTabs` rendered by the brand and health pages, not by new layouts; the health entry was removed from `lib/nav/settings-menu.ts`.
- [ ] T026 [US1] Delete `components/layout/sidebar.tsx`, `components/layout/app-bar-button.tsx`, the `focus-ring-appbar`, `nav-pill` and `nav-pill-surface` utilities and the `--appbar-*` tokens in `app/globals.css` once `rg` shows zero usages (FR-023) Open: `sidebar.tsx` became the rail and `app-bar-button.tsx` is still used; the unused utilities and tokens are removed by the codemod (T074).
- [x] T027 [US1] Update `e2e/nav.spec.ts` (5 links with Home and Create, History label, Brand active on `/app/health`, account entries via the avatar menu, all pre-existing routes in `ROUTES` plus `/app/health`, `/app/planner`, `/app/studio`, `/app/campaigns`, `/app/rules`) and `e2e/theme.spec.ts` (theme switch from the account menu) (FR-017, FR-022, FR-059)

**Checkpoint**: US1 deliverable on its own: new look plus new shell.

---

## Phase 4: User Story 2 - Studio in three steps (Priority: P1) Core flow

**Goal**: 3-step wizard per `contracts/studio-wizard.md` with an identical request payload.

**Independent Test**: Quickstart Scenario 2: parity unit test green, at most 5 taps from Beranda with defaults, `?step` deep links, prefill landing, error routing, browser back.

- [x] T028 [US2] Extract the pure state into `lib/campaign/brief-payload.ts` (`initialBriefState`, `buildBrief`, `briefFieldErrors`, promo field rules and date helpers moved verbatim from `components/campaign/brief-form-umkm.tsx`, plus `applySmartDefaults`) and `lib/campaign/brief-steps.ts` (`BRIEF_STEPS`, `BRIEF_FIELD_STEP`, `stepForField`, `firstIncompleteStep`, `parseStep`); smart defaults: Shopee and WA Status when offered and not prefilled, brand default preset (FR-025, FR-026, FR-028, FR-029)
- [x] T029 [P] [US2] Add `lib/campaign/brief-payload.test.ts` (bun test): `buildBrief` deep-equals every fixture in `lib/campaign/__fixtures__/brief-payloads.json`; every `BriefFormState` field is owned by exactly one step; `parseStep` fallbacks; `firstIncompleteStep` for empty, partial and complete states; smart defaults do not override prefill (FR-026, FR-059)
- [x] T030 [US2] Add the client hook `components/campaign/brief/use-brief-form.ts`: shared state, estimate and pre-check debouncing, MAJOR confirmations, submit through the unchanged `startCampaignRun` Server Action, refusal and field error mapping to steps; identical submit-disable conditions (FR-030, FR-031)
- [x] T031 [US2] Add `components/campaign/brief/brief-wizard.tsx`: stepper with error states, `?step` read and `router.push` with `scroll: false`, step guards, deep-link resolution to the first incomplete step, focus management on error, 8 px step slide with reduced-motion fallback, sticky footer (FR-011, FR-024, FR-027, FR-028, FR-030) Implemented as: `window.history.pushState` for a shallow step change (no `router.push`); steps that fail Next or Start, including server field errors, show the stepper error state until passed.
- [x] T032 [P] [US2] Add `components/campaign/brief/step-product.tsx` (product grid from `components/campaign/product-picker.tsx`, "Foto baru" link to `/app/library/upload?returnTo=<studio url>`), and accept a `returnTo` limited to `/app/studio` paths in `app/(seller)/app/library/upload/page.tsx` (FR-024, FR-032) Implemented as: `lib/nav/return-to.ts` (`safeReturnTo` allows only `/app/studio` paths, `libraryUploadHref`), with unit tests; the upload page and panel offer "Back to your promo".
- [x] T033 [P] [US2] Add `components/campaign/brief/step-promo.tsx` (goal and occasion chips, promo type, prices and period, `components/campaign/channel-picker.tsx` with smart defaults, "Pakai rencana" link to `PLANNER_HREF`) (FR-024, FR-025, FR-033)
- [x] T034 [P] [US2] Add `components/campaign/brief/step-style.tsx` (preset cards from `components/campaign/preset-picker.tsx`, inline `precheck-panel` and `estimate-bar`, sticky Buat promo at 48 px) and `components/campaign/brief/more-options-sheet.tsx` (drawer with details and claims, regulated toggles, display, `components/campaign/brief/style-references.tsx`, languages, engine; changed-options count; no free prompt box) (FR-024, FR-031, FR-034)
- [x] T035 [US2] Mount `BriefWizard` in `app/(seller)/app/studio/page.tsx` with the existing prefill resolution (`fromRunId`, `revisionOf`, `styleRef`) and `step` param, move the planner entry into step 2, then delete `components/campaign/brief-form-umkm.tsx` once T029 passes (FR-024, FR-029) Implemented as: `components/campaign/brief-form-umkm.tsx` kept as a thin wrapper around `BriefWizard`, so the page import is unchanged.
- [x] T036 [US2] Update merge-only specs `e2e/dev/studio.spec.ts` and `e2e/dev/happy-path.spec.ts` for the 3 steps (selectors and step navigation only; same single quota-safe run) (FR-059)

**Checkpoint**: US1 and US2 together form the P1 release.

---

## Phase 5: User Story 3 - Beranda hub and verdict-first result (Priority: P2) Core flow

**Goal**: Beranda with clay header block, next-moment card, continue item, checklist; result led by the verdict block with sticky actions.

**Independent Test**: Quickstart Scenario 3, including the network comparison (no new endpoint).

- [x] T037 [US3] Add `components/home/home-header-block.tsx` (clay block: greeting with shop name, `CreditBalance`, brand score streamed in its own Suspense from `getSellerHealthCard` with a skeleton; white text; `focus-ring-inverse`) (FR-004, FR-035) Implemented as: header block inline in `app/(seller)/app/page.tsx`; the brand score stays in the streamed health card below it.
- [ ] T038 [P] [US3] Restyle `components/planner/planner-entry-card.tsx` as the teal next-moment card (moment name, days left, opens the planner; fallback copy when no moment) (FR-036) Open: the teal card shows no moment name or days left (would need the planner calendar request).
- [x] T039 [P] [US3] Add `components/home/continue-card.tsx` selecting the latest running run or result awaiting the seller's check from the runs `app/(seller)/app/page.tsx` already loads (FR-036)
- [ ] T040 [P] [US3] Add `components/home/getting-started-checklist.tsx` (upload photos, set up brand kit, first promo) with done marks from `listLibraryAssets`, `getBrand` and the loaded runs; hidden when all done (FR-037) Open: done marks come only from the loaded runs; library and brand kit state are not read.
- [x] T041 [US3] Recompose `app/(seller)/app/page.tsx`: header block, checklist for new tenants, next-moment card, continue card, recent results (`components/runs/run-list.tsx`), self-test launcher, health card in Suspense (FR-035, FR-036) Implemented as: composed inline in `app/(seller)/app/page.tsx` (no `components/home/`).
- [x] T042 [US3] Add `components/campaign/verdict-block.tsx` (teal pass, amber review, crimson refused; "N dari M cek lolos"; rule ids and fix hints when not passing) and render it first in `components/campaign/result-view.tsx` (FR-004, FR-038)
- [x] T043 [US3] Enlarge candidates and add the sticky action bar (Share to WhatsApp espresso, Download pack sand) in `components/campaign/result-view.tsx`, restyling `components/listing-pack/{export-bar,share-to-whatsapp}.tsx`; export gating and approval recording unchanged (FR-039) Implemented as: Share and Download link to the listing-pack page, so the result screen makes no extra request.
- [x] T044 [P] [US3] Restyle the live run timeline `components/campaign/run-view.tsx`, `components/campaign/run-timeline/*`, `components/campaign/timeline/*`, `components/runs/run-timeline.tsx` with no behavior change (FR-040)

---

## Phase 6: User Story 4 - Remaining seller surfaces (Priority: P2)

**Goal**: No seller page mixes Fluent and JagaRupa grammar; all states preserved.

**Independent Test**: Quickstart Scenario 4 across every seller route, both widths and themes.

- [x] T045 [P] [US4] Restyle Pustaka `app/(seller)/app/library/**`, `components/library/*`, `components/images/*`, `components/campaign-library/*`, `app/(seller)/app/campaigns/**`: Foto | Kampanye switcher at the top, "Tambah foto" as the single clay action (FR-041, FR-042)
- [x] T046 [P] [US4] Restyle Riwayat `app/(seller)/app/runs/**`, `components/runs/{run-list,run-status-badge,run-kind-label}.tsx` with plain-language status chips (running sand, finished teal tint, needs check amber tint, refused or failed crimson, cancelled neutral) (FR-041, FR-043)
- [x] T047 [P] [US4] Restyle Merek Kit `app/(seller)/app/brand/**` (setup, review, regulated, history) and `components/brand/*` (FR-041)
- [x] T048 [P] [US4] Restyle Kesehatan `app/(seller)/app/health/**` (rules, safety) and `components/health/*`, `components/guardian/*` (FR-041)
- [x] T049 [P] [US4] Restyle the planner `app/(seller)/app/planner/**` and `components/planner/*`; update `e2e/planner.spec.ts` and `e2e/brand.spec.ts`, `e2e/library.spec.ts` if selectors moved (FR-041, FR-059)
- [x] T050 [P] [US4] Restyle the account area `app/(seller)/app/account/**`, `app/(seller)/app/settings/**`, `app/(seller)/app/rules/**`, `components/{approval,audit,rules,tenancy}/*` (FR-041)
- [x] T051 [P] [US4] Restyle Studio replays and run pages `app/(seller)/app/studio/{replays,runs}/**` and `components/campaign/{replays-list,replay-badge,contact-sheet,candidate-image,copy-card,findings-list,finding-overlay,loop-indicator,reason-chips,refusal-banner,cancel-dialog}.tsx` (FR-041)
- [x] T052 [US4] Verify and restyle loading, empty, error and demo view-only states in `app/(seller)/app/{loading,error}.tsx` and every seller route touched in T045 to T051 (FR-044)

---

## Phase 7: User Story 5 - Login and public pages (Priority: P2)

**Goal**: Panel grammar for every public page; split login.

**Independent Test**: Quickstart Scenario 5, signed out.

- [ ] T053 [US5] Add `components/public/state-page.tsx` (clay panel plus white content area side by side from `md`, stacked compact panel on mobile, language and theme toggles in the panel header, one primary action slot) (FR-047) Open: `components/public/state-page.tsx` is a centered tile layout, not the clay panel layout.
- [x] T054 [US5] Rebuild `app/(public)/login/page.tsx` and `app/(public)/login/login-client.tsx` on the panel layout: promise, demo tiles, white form with email and password, Microsoft and demo sign-in each behind its existing flag, 48 px primary on mobile, MII builder credit (FR-004, FR-045)
- [ ] T055 [P] [US5] Add three optimized static demo product tiles `public/login/demo-{1,2,3}.webp` from the seeded demo tenant photos with a visible "Demo" label; no request before sign-in, no testimonials or metrics (FR-046) Open: the login panel uses three proof chips instead of demo product tiles.
- [ ] T056 [P] [US5] Move `app/(public)/no-access/page.tsx`, `app/offline/page.tsx` (with `offline-retry.tsx`), `app/error.tsx`, `app/global-error.tsx` and `app/not-found.tsx` onto the panel layout with exactly one primary action each (FR-047) Open: these pages moved to the centered state page, not the panel layout (depends on T053).
- [x] T057 [P] [US5] Restyle the public rating page `app/(public)/rate/[token]/page.tsx` and `components/rate/*`: panel grammar for intro, done and invalid-link screens, design language for rating steps (FR-047)

---

## Phase 8: User Story 6 - Ops console on the shared rail (Priority: P3)

**Goal**: Ops shell on the shared rail with a teal OPS tag, dense mode.

**Independent Test**: Quickstart Scenario 6 as a platform operator.

- [x] T058 [US6] Rebuild `components/ops/ops-shell.tsx` and `components/ops/ops-nav.tsx` on `components/layout/rail.tsx` with the teal OPS tag and `OPS_MENU` destinations unchanged; account menu with the seller app link for operators with a tenant; wire `app/(ops)/ops/layout.tsx` (FR-048) Implemented as: own rail in `components/ops/ops-shell.tsx` plus `components/ops/ops-mobile-menu.tsx`.
- [x] T059 [US6] Apply `.density-compact` on the ops root in `app/(ops)/ops/layout.tsx`, use the dense `components/ui/table.tsx` variant (36 px rows, tabular figures) and a `stat-card` KPI row in `components/ops/ops-summary.tsx` (FR-049) Implemented as: dense styles in `components/ops/dense.ts` and `ops-page-header.tsx` instead of a `.density-compact` class.
- [x] T060 [P] [US6] Restyle ops pages `app/(ops)/ops/{health,eval,audit,traces}/**` and `components/{ops,eval}/*`, charts in `components/charts/*` with the chart palette, teal good, crimson bad (FR-006, FR-050)

---

## Phase 9: Documentation

**Purpose**: Keep runtime guidance and docs aligned (constitution governance, FR-056).

- [x] T061 [P] Rewrite `.agent/docs/brand-guidelines.md` for the JagaRupa design language (roles, type ramp, shape, states, motion, icons, color blocking rules, shell and IA, wizard, panel grammar, dense mode, contrast pairs) linking `specs/017-jagarupa-design-language/contracts/design-tokens.md`
- [x] T062 [P] Update the design paragraphs of `AGENTS.md`, `CLAUDE.md` and `GEMINI.md` (replace Fluent 2 / MII blue / Segoe UI with JagaRupa Terakota v2, Bricolage Grotesque + Onest + JetBrains Mono, new shell and Studio wizard paths)
- [x] T063 [P] Update Fluent mentions and paths in `.agent/docs/{tech-stack,baseline,folder-structure,overview}.md` (new `components/home/`, `components/layout/rail.tsx`, `components/campaign/brief/*`, `lib/campaign/brief-payload.ts` and `lib/campaign/brief-steps.ts`, removed sidebar and app bar)
- [x] T064 Generate `DESIGN.md` at the repo root with impeccable `document` after Phase 8
- [x] T065 Log the session in `.agent/memory/2026-10-03.md` and index it in `.agent/memory/README.md`

---

## Phase 10: Verification

**Purpose**: Prove the spec outcomes before the codemod.

- [x] T066 Run `bun run typecheck`, `bun run lint`, `bun run check:i18n`, `bun run check:bundle`, `bun run test:unit` and `bash scripts/check-no-em-dash.sh`; fix failures (FR-054, FR-059)
- [ ] T067 Run `bun run test:e2e` (nav, theme, library, brand, planner smoke specs) and confirm every pre-existing seller route renders (FR-022, FR-059) Open: only `nav.spec` and `theme.spec` were run (14/14 on a production build); library, brand, planner and the self-test write to the shared dev tenant.
- [x] T068 Check every pair of `contracts/design-tokens.md` section 3 against the final values in `app/globals.css` for light and dark (one-off script, not committed) and spot check rendered pages; fix failures (FR-003, FR-052, FR-060)
- [x] T069 Run impeccable `detect` once over the changed UI (`app/`, `components/`) and resolve findings (FR-060)
- [ ] T070 Capture the `after` reference set with `VISUAL=1 bunx playwright test e2e/visual/screens.spec.ts` (36 shots), review against design.md, measure 44 px targets and 48 px primaries at 390 px, and attach the set to the PR (FR-052, FR-060) Open: the 36-shot `after` set was not captured (depends on T002).
- [ ] T071 Scope gates: `git diff --exit-code main -- services/ contracts/` is empty; `rg` finds no `shadow-`, `backdrop-blur`, `bg-gradient`, `037EC5`, `Sparkles` or emoji icons in `app/` and `components/`; Beranda and result network panels show no new endpoint (FR-005, FR-013, FR-055) Open: services and contracts are untouched, but `app/globals.css` still defines `--shadow-*: none` and the deprecated slop utilities until the codemod (T074) removes them.

**Checkpoint**: Repaint and IA verified; open the PR. The codemod follows as a separate change.

---

## Phase 11: User Story 7 - Token rename codemod (Priority: P3)

**Goal**: Rename Fluent token names to role names with no visual change, as its own change after Phase 10.

**Independent Test**: Quickstart Scenario 8: dry run report, apply, second run zero, grep zero, gates green, screenshots identical.

- [x] T072 [US7] Write `scripts/codemods/rename-tokens.ts` (research R10): ordered map from `contracts/design-tokens.md` section 4, Tailwind prefix and variant aware, CSS custom property aware, `--dry-run` per-file report, idempotent, fails without writing on unmapped Fluent prefixes, on remove entries with remaining usages, or on merge entries whose phase 1 values differ (FR-057)
- [ ] T073 [US7] Capture the `pre-codemod` reference set with `e2e/visual/screens.spec.ts`, run the codemod with `--dry-run` over `app/`, `components/`, `lib/` and `app/globals.css`, and review the report (FR-057)
- [ ] T074 [US7] Apply the codemod, then delete dead tokens and utilities (`ease-fluent*` aliases, `curve-*`, `fluent-shadow-*`, `elevation-*`, slop utilities, `--font-geist-mono`) from `app/globals.css` (FR-058)
- [ ] T075 [US7] Verify: a second codemod run reports 0 replacements; `rg -n "neutral-(bg|fg|stroke)[0-9]|subtle-(hover|pressed|selected)|ease-fluent|appbar-|login-panel-|large-title" app components lib` prints nothing; T066 and T067 gates pass; the reference set matches `pre-codemod` (FR-058)
- [ ] T076 [US7] Update token names in `.agent/docs/brand-guidelines.md`, `AGENTS.md`, `CLAUDE.md` and `GEMINI.md` to the role names (FR-056, FR-058)

---

## Dependencies and Execution Order

### Phase dependencies

- **Phase 1 Governance**: no dependencies; T002 and T003 MUST run before any visual change (T005) and before T028 respectively.
- **Phase 2 Foundation**: after Phase 1; blocks all user stories.
- **Phase 3 US1**: after Phase 2.
- **Phase 4 US2**: after Phase 2; independent of US1 except that its e2e update (T036) runs after T027 for consistent selectors.
- **Phase 5 US3**: after Phase 2; T041 assumes the shell of US1 (header block below the slim header) but is testable on the old shell.
- **Phase 6 US4**: after Phase 2; T049 after T018 (nav active rules for planner).
- **Phase 7 US5**: after Phase 2.
- **Phase 8 US6**: after T020 (shared rail).
- **Phase 9 Docs**: after the stories it documents; T064 after Phase 8.
- **Phase 10 Verification**: after Phases 3 to 9.
- **Phase 11 US7**: after Phase 10 is green and merged or at least reviewed; separate change.

### Within stories

- T018 before T020 to T025; T026 after T020 to T025; T027 last in US1.
- T028 before T029 and T030; T030 before T031; T031 before T032 to T034; T035 after T029 to T034; T036 last in US2.
- T042 before T043.
- T053 before T054, T056, T057.
- T058 before T059 and T060.
- T072 before T073 before T074 before T075 before T076.

### Story completion order

US1 (P1) and US2 (P1), then US3 and US4 and US5 (P2) in any order, then US6 (P3), verification, then US7 (P3).

## Parallel Examples

```text
Phase 1: T002, T003, T004 together.
Phase 2 after T005 to T010: T011, T012, T013, T014, T015, T016, T017 together (different files).
US1: T019 alongside T018 to T020.
US2 after T031: T032, T033, T034 together.
US3: T038, T039, T040, T044 together, then T041.
US4: T045 to T051 together, then T052.
US5 after T053: T055, T056, T057 together with T054.
Docs: T061, T062, T063 together.
```

## Implementation Strategy

1. **MVP (P1)**: Phases 1 to 4. The value remap alone (Phase 2) already ships the new identity everywhere; US1 adds the new shell and US2 the 3-step Studio. Validate with quickstart Scenarios 1 and 2.
2. **Increment (P2)**: US3 (Beranda and verdict), US4 (remaining seller pages), US5 (login and public), each validated with its quickstart scenario.
3. **Increment (P3)**: US6 ops, then docs and full verification (Phases 9 and 10), open the PR.
4. **Follow-up change**: US7 codemod in its own PR with before and after captures.

## FR Coverage

| FR | Tasks |
|---|---|
| FR-001 | T005 |
| FR-002 | T005 |
| FR-003 | T005, T013, T068 |
| FR-004 | T005, T037, T042, T054 |
| FR-005 | T005, T007, T015, T071 |
| FR-006 | T006, T060 |
| FR-007 | T008 |
| FR-008 | T009 |
| FR-009 | T010, T012, T014 |
| FR-010 | T010, T012, T014 |
| FR-011 | T010, T031 |
| FR-012 | T011 |
| FR-013 | T005, T017, T071 |
| FR-014 | T012, T013, T014, T015, T016 |
| FR-015 | T017 |
| FR-016 | T018, T021 |
| FR-017 | T018, T027 |
| FR-018 | T021, T023 |
| FR-019 | T020, T024 |
| FR-020 | T022 |
| FR-021 | T019, T025 |
| FR-022 | T018, T025, T027, T067 |
| FR-023 | T026 |
| FR-024 | T031, T032, T033, T034, T035 |
| FR-025 | T028, T033 |
| FR-026 | T003, T028, T029 |
| FR-027 | T031 |
| FR-028 | T028, T031 |
| FR-029 | T028, T035 |
| FR-030 | T016, T030, T031 |
| FR-031 | T030, T034 |
| FR-032 | T032 |
| FR-033 | T033 |
| FR-034 | T034 |
| FR-035 | T037, T041 |
| FR-036 | T038, T039, T041 |
| FR-037 | T040 |
| FR-038 | T042 |
| FR-039 | T043 |
| FR-040 | T044 |
| FR-041 | T045, T046, T047, T048, T049, T050, T051 |
| FR-042 | T045 |
| FR-043 | T046 |
| FR-044 | T052 |
| FR-045 | T054 |
| FR-046 | T055 |
| FR-047 | T053, T056, T057 |
| FR-048 | T058 |
| FR-049 | T059 |
| FR-050 | T060 |
| FR-051 | T004 |
| FR-052 | T068, T070 |
| FR-053 | T022 |
| FR-054 | T066 |
| FR-055 | T071 |
| FR-056 | T001, T061, T062, T063, T064, T076 |
| FR-057 | T072, T073 |
| FR-058 | T074, T075, T076 |
| FR-059 | T027, T029, T036, T049, T066, T067 |
| FR-060 | T002, T068, T069, T070 |

## Phase 12: Deep polish after the live critique (2026-10-04)

Source: impeccable critique (22/40) on 80 live screenshots; plan in the session plan.md.

- [x] T077 Layout and motion foundation: two widths, `PageGrid`, PageHeader spec, `NoticeChip`, sand info bar, `FilterSelect`, motion utilities, `useCountUp`, document scrolling shell, no bottom nav inside Studio, `bottom-above-nav`, `text-dense`
- [x] T078 Additive run summary fields (`heroThumbUrl`, `title`, `occasion`, `channels`, `verdictStatus`), contract snapshot, generated types, api tests
- [x] T079 Home hub with promo thumbnails, next moment with product, This month summary, checklist
- [x] T080 Studio live preview rail and preset preview tiles; step 2 preselects the next moment; one-line rules check
- [x] T081 State-aware result (Fix N things, pass celebration, blocked) and pack showing every brief channel
- [x] T082 History table with thumbnails, Promos / All activity, run detail phases
- [x] T083 Library, upload examples, asset detail, campaigns empty state
- [x] T084 Brand kit board and overflow actions, health score tone and collecting-data state
- [x] T085 Planner coming-up rail, calendar pills, wizard summary rail
- [x] T086 Account two-column, rules topics nav, engines radio list, audit empty state
- [x] T087 Ops dense KPI strip, eval readiness strip, labels copy, traces recent runs, audit tenant picker
- [x] T088 Login demo tiles and panel grammar for 404, offline, no-access and error pages
- [x] T089 Seller copy pass in en and id
- [x] T090 Demo product photos with gpt-image-2, dev demo library reset and reseed, brand kit regenerated
- [x] T091 Verification: checks, api tests, e2e, bundle budget, recapture, layout metrics, detector
