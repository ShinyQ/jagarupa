# Implementation Plan: JagaRupa Design Language and UX Revamp

**Branch**: `017-jagarupa-design-language` | **Date**: 2026-10-03 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/017-jagarupa-design-language/spec.md`; design source of truth `/specs/017-jagarupa-design-language/design.md`.

## Summary

Replace the inherited Fluent 2 / MII-blue look with the JagaRupa design language (Terakota v2 color blocking on white work surfaces, espresso ink and rail, Bricolage Grotesque + Onest + JetBrains Mono, pure flat) and simplify the seller journey, frontend only. Phase 1 remaps the values of the existing tokens in `app/globals.css` so every screen repaints with no markup change, loads the three fonts through `next/font`, remaps the type ramp, restyles `components/ui/*` primitives and ships a JagaRupa mark, icons and theme color. On top of it: a new seller shell (shared espresso rail on desktop, bottom bar with a center clay Create on mobile, avatar account menu, Merek brand tabs covering `/app/health`) driven by a new `SELLER_MENU` with unchanged URLs; a 3-step Studio wizard (Produk, Promo, Gaya) built from the existing 812-line brief form by extracting a pure state and payload module (`lib/campaign/brief-payload.ts` and `lib/campaign/brief-steps.ts`, parity-tested against recorded fixtures) plus a hook and three step components; a Beranda hub with a clay header block and a teal next-moment card; a result screen led by a Guardian verdict block; restyled remaining seller, public (panel grammar) and ops (dense mode on the shared rail) surfaces. Governance and docs are aligned (constitution 2.4.0 already amended). Last, a separate mechanical codemod renames Fluent token names to role names with no visual change. No backend, API contract, Server Action signature or network change.

## Technical Context

**Language/Version**: TypeScript 5 with Next.js 16 App Router, React 19, Tailwind CSS v4 (`@theme inline` tokens in `app/globals.css`); Bun for scripts and unit tests.

**Primary Dependencies**: existing Radix / shadcn primitives in `components/ui/*`, `lucide-react`, `next-intl`, `next/font/google` (Bricolage Grotesque, Onest, JetBrains Mono), `@playwright/test`. No new runtime dependency.

**Storage**: N/A (no data changes; theme and language preferences use the existing mechanisms).

**Testing**: `bun run typecheck`, `bun run lint`, `bun run check:i18n`, `bun run check:bundle`, `bash scripts/check-no-em-dash.sh`, `bun run test:unit` with one new parity and step-routing test (`lib/campaign/brief-payload.test.ts`), `bun run test:e2e` smoke specs updated for the IA (`e2e/nav.spec.ts`, `e2e/theme.spec.ts`, and planner, brand, library specs if selectors move); merge-only `e2e/dev/*` specs updated for the wizard. Manual: `e2e/visual/screens.spec.ts` (`VISUAL=1`) reference captures, impeccable `detect`, contrast spot check.

**Target Platform**: `ca-jr-web`; mid-range Android Chrome at 360 to 390 px first, desktop Chromium and Edge at 1440 px; installed PWA.

**Project Type**: Web application (Next.js at repo root; FastAPI in `services/api` untouched).

**Performance Goals**: no regression in seller first load: fonts are 3 variable families, Latin subset, `display: swap` with metric-adjusted fallback; seller bundle check stays green; Beranda still streams health and brand score in Suspense; wizard step change under 100 ms (client state only).

**Constraints**: no backend, contract or network change (FR-055); URLs stable (FR-022); pure flat and anti-slop (constitution VII, doc 20 U1 to U5); WCAG 2.2 AA (FR-003, FR-052); English default with full Bahasa (XII); no em dashes (XIV); demo policy untouched (`internalFetch`); no new runtime dependency.

**Scale/Scope**: 7 user stories, 60 FRs; about 45 seller, public and ops routes restyled; about 60 `components/ui` primitives reviewed; about 2,700 Fluent token usages repainted by value in phase 1 and renamed by the codemod in phase 2; 3 UI contracts; 1 new unit test; about 20 new i18n keys per language.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | Pure UI change. The wizard submits through the unchanged `startCampaignRun` Server Action; Beranda and result reuse existing Server Actions (`getCredits`, `listRuns`, `getSellerHealthCard`, `listLibraryAssets`, `getBrand`); no new Route Handler, no browser call to FastAPI; fonts are served from the app origin (downloaded at build by `next/font`). | Pass |
| II | Tenancy From the Token | No data access changes; nav and menus read the existing session (`hasPlatformOps` for the ops link only). No tenant id enters URLs or forms. No new tenant-data feature, so no new cross-tenant test is required. | Pass |
| III | Rules as Data, Code Before Models | Rule ids, severities and fix hints shown in the verdict block and pre-check come unchanged from the existing data; BLOCKER and MAJOR handling in the wizard is identical (FR-031). | Pass |
| IV | Real Product Fidelity | No change to generation or composite-back; the UI recedes around the seller's real photos (large candidates, product grid). | Pass |
| V | Brand Guardian Order | Verdict block only presents the existing Guardian outcome; export still requires the seller's own download, ZIP or share and blocked assets stay non-exportable (FR-039). | Pass |
| VI | Exact Text Is Typeset, Never Generated | Composer, templates and brand-kit fonts (`public/fonts`) untouched (FR-055); UI fonts are separate. | Pass |
| VII | Anti AI-Slop by Construction | This feature implements the amended principle: JagaRupa design language, pure flat (all shadow tokens none, slop utilities removed), color blocking on white work surfaces, no cream-dominant ground, no serif display, no sparkle or emoji icons, no free prompt box in the wizard (FR-004, FR-005, FR-012, FR-034). Impeccable `detect` review (FR-060). | Pass |
| VIII | Channel Packs Are the Output Contract | Channel choices and export packs unchanged; only the step that hosts the channel picker moves. | Pass |
| IX | Model and Cost Ceilings | IDR and credit estimate still shown before start, inline on step 3 next to Create (FR-024, FR-031); engine selection unchanged in "Opsi lain". | Pass |
| X | Observability and Auditability | No change to spans, audit records or approvals; export approval recording unchanged. | Pass |
| XI | Security and Privacy | No new secrets, identities or data flows; login demo tiles are static committed images of seeded demo products (no customer data, no request before sign-in, FR-046); demo restrictions stay centralized. | Pass |
| XII | English Default UI, Bahasa Supported, i18n From Day One | All new strings in `messages/en.json` and `messages/id.json` from the first commit (FR-051), English default kept; mobile-first PWA with the JagaRupa pure-flat language (spec 017 is the one XII references). | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | No API, SSE, schema or MCP contract changes (SC-011 gate: `git diff` on `services/` and `contracts/` empty). Tests stay minimal: one unit test proving payload parity and step routing, smoke e2e updates; no mock mode added (visual captures use the demo session on a real environment or the existing local smoke setup). | Pass |
| XIV | Writing Style: No Em Dashes | Spec, docs, copy, code and commits checked with `scripts/check-no-em-dash.sh` (FR-054). | Pass |

Development workflow: spec, plan and tasks on branch `017-jagarupa-design-language`; constitution 2.4.0 amendment and PRODUCT.md land in the same PR (T001). Post-design re-check (after Phase 1 contracts): unchanged, all Pass. Interpretations are recorded in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/017-jagarupa-design-language/
├── design.md            # Approved brainstorming design (source of truth)
├── spec.md              # Feature specification
├── plan.md              # This file
├── research.md          # Phase 0 decisions (R1 to R12)
├── quickstart.md        # Validation guide
├── contracts/
│   ├── design-tokens.md # Color roles, type, shape, contrast pairs, rename map
│   ├── seller-nav.md    # Destinations, active rules, account menu, brand tabs
│   └── studio-wizard.md # Step field ownership, navigation rules, parity
├── checklists/
│   └── requirements.md  # Spec quality checklist
└── tasks.md             # Phase 2 output (/speckit.tasks)
```

No `data-model.md`: the feature has no persisted entities; UI entities are defined in the contracts.

### Source Code (repository root)

```text
app/
├── globals.css                         # phase 1 value remap, fonts, ramp, radii, states, motion; phase 2 renamed
├── layout.tsx                          # next/font (Bricolage Grotesque, Onest, JetBrains Mono), themeColor light/dark
├── manifest.ts                         # theme and background colors
├── error.tsx, global-error.tsx, not-found.tsx, offline/   # panel grammar
├── (public)/login/{page,login-client}.tsx                 # split layout, clay panel, demo tiles
├── (public)/no-access/page.tsx, (public)/rate/[token]/page.tsx
├── (seller)/app/
│   ├── layout.tsx                      # passes ops flag to AppShell
│   ├── page.tsx                        # Beranda hub
│   ├── brand/layout.tsx                # NEW: brand tabs (no URL change)
│   ├── health/layout.tsx               # NEW: brand tabs (no URL change)
│   ├── studio/page.tsx                 # mounts BriefWizard, reads ?step
│   └── ... (library, campaigns, runs, planner, account, settings, rules: restyle only)
└── (ops)/ops/layout.tsx                # ops shell on shared rail, dense mode

components/
├── ui/*                                # restyled primitives; stepper step states; icon-stroke constant
├── layout/
│   ├── app-shell.tsx                   # rail + slim header + bottom bar
│   ├── rail.tsx                        # NEW: shared espresso rail (seller and ops)
│   ├── command-palette-trigger.tsx, notification-bell.tsx, language-toggle.tsx, theme-toggle.tsx  # restyled, menu variants
│   └── sidebar.tsx, app-bar-button.tsx # REMOVED
├── seller/{bottom-nav,seller-header,brand-mark}.tsx, seller/account-menu.tsx (NEW)
├── public/state-page.tsx               # NEW: panel grammar for public and fallback pages
├── brand/brand-tabs.tsx                # NEW
├── home/{home-header-block,continue-card,getting-started-checklist}.tsx   # NEW
├── campaign/
│   ├── brief/{use-brief-form.ts,brief-wizard.tsx,step-product.tsx,step-promo.tsx,step-style.tsx,more-options-sheet.tsx}  # NEW
│   ├── brief-form-umkm.tsx             # REMOVED after parity
│   ├── verdict-block.tsx               # NEW
│   └── result-view.tsx, run-view.tsx, run-timeline/*, timeline/*   # restyle, verdict first, sticky actions
├── ops/{ops-shell,ops-nav}.tsx         # on shared rail, OPS tag
└── charts/*, planner/*, library/*, runs/*, health/*, ... # restyle

lib/
├── nav/seller-menu.ts                  # new SELLER_MENU, ACCOUNT_MENU, isAccountRoute, sellerTitleKey
├── nav/brand-tabs.ts                   # NEW
├── campaign/brief-payload.ts           # NEW: pure initialBriefState, buildBrief, briefFieldErrors, smart defaults
├── campaign/brief-steps.ts             # NEW: BRIEF_STEPS, BRIEF_FIELD_STEP, firstIncompleteStep, parseStep
├── campaign/brief-payload.test.ts      # NEW: parity + step routing
├── campaign/__fixtures__/brief-payloads.json   # NEW: recorded pre-refactor payloads
└── config/constants.ts                 # themeColor #C8502D

messages/{en,id}.json                   # nav, account menu, steps, home, verdict, login panel, brand tabs, ops tag
public/icons/*, public/login/demo-*.webp # JagaRupa mark icons; static demo tiles
scripts/codemods/rename-tokens.ts       # NEW (US7)
e2e/nav.spec.ts, e2e/theme.spec.ts, e2e/dev/{studio,happy-path}.spec.ts  # updated
e2e/visual/screens.spec.ts              # NEW, manual (VISUAL=1)
docs: .agent/docs/{brand-guidelines,tech-stack,baseline,folder-structure,overview}.md, AGENTS.md, CLAUDE.md, GEMINI.md,
      docs/research/technical/20-anti-ai-slop.md, PRODUCT.md, DESIGN.md (generated), .specify/memory/constitution.md (2.4.0)
```

**Structure Decision**: Frontend-only change inside the existing Next.js app, following the single-home rule: design primitives in `components/ui/`, shell in `components/layout/` and `components/seller/`, feature UI in `components/<domain>/`, navigation data in `lib/nav/`, pure feature logic in `lib/campaign/`. `services/` and `contracts/` are not touched. The codemod lives under `scripts/codemods/` and runs in its own change after verification.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|---|---|---|
| Temporary mismatch between Fluent token names and JagaRupa values (phase 1) until the US7 codemod | Repaints about 2,700 usages in about 300 files with a one-file, reviewable diff and zero markup risk | Renaming and repainting together creates one unreviewable diff that mixes visual and mechanical changes and cannot be bisected |
| Pure brief state and payload builder in `lib/campaign/` while design.md lists the hook under `components/campaign/brief/` | `bun run test:unit` covers `./lib` only; the parity test is the proof that the request is identical (FR-026); the hook and step components stay under `components/campaign/brief/` as designed | Keeping the builder in the component file leaves parity untested or requires a second test runner |
| One new unit test beyond the constitution's minimal test set (XIII) | Proves "no contract change" for every prefill variant without Azure or image runs | Proving parity through e2e on `dev` would spend image quota and not cover all prefill variants |
| Design values adjusted for AA where design.md falls short (input border role, clay-700 on clay-50, inverse focus on color blocks, chart labels) | FR-003 and PRODUCT.md require WCAG 2.2 AA | Shipping design.md values as written fails 1.4.3 and 1.4.11 on controls, selected states and charts |
| Manual visual capture spec (`e2e/visual/screens.spec.ts`) skipped by default | FR-060 needs a repeatable 36-shot reference set before and after the repaint and the codemod | Committed screenshot snapshots are flaky across platforms and bloat the repo; ad hoc manual captures are not repeatable |
