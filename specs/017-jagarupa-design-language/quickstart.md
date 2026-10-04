# Quickstart: Validate JagaRupa Design Language and UX Revamp

Validation guide for `017-jagarupa-design-language`. It proves the spec outcomes; implementation details live in `tasks.md`. Contracts: [design-tokens](contracts/design-tokens.md), [seller-nav](contracts/seller-nav.md), [studio-wizard](contracts/studio-wizard.md).

## Prerequisites

- `bun install` done; backend reachable as for normal local development (`INTERNAL_API_URL`), or the local smoke setup used by `bun run test:e2e`.
- Demo login enabled (`DEMO_LOGIN_ENABLED` unset or `true`) for the seeded tenant `t-umkm-busari`.
- A platform operator account for the ops scenarios.

## Gates (run on every PR of this feature)

```bash
bun run typecheck
bun run lint
bun run check:i18n
bun run check:bundle
bun run test:unit                 # includes lib/campaign/brief-payload.test.ts (payload parity)
bash scripts/check-no-em-dash.sh
bun run test:e2e                  # nav, theme, library, brand, planner smoke specs
git diff --exit-code main -- services/ contracts/   # SC-011: must print nothing
```

## Scenario 1: Look and shell (US1)

1. Open `/app` at 390 x 844 and 1440 x 900, light then dark.
2. Expect: white cards on `#F7F3EF` canvas (dark `#171311`), clay primary, Onest body and Bricolage headings (DevTools computed `font-family`), no `box-shadow`, `backdrop-filter` or gradient on any element.
3. Phone: bottom bar has 5 links in order Home, Library, Create (clay, center), History, Brand. Desktop: espresso rail with "Create promo" on top and the avatar at the bottom.
4. Visit `/app/health/safety` (Brand active, Health tab selected), `/app/planner` (Create active), `/app/campaigns` (Library active), `/app/settings` (nothing active, avatar selected).
5. Open the avatar menu with the keyboard (Tab, Enter, arrows, Escape); switch language and theme from it.
6. Install or inspect the manifest: clay theme color, JagaRupa mark icons; search the built CSS for `037EC5`: no match.

## Scenario 2: Studio wizard (US2)

1. From Beranda tap Create, pick a product, Next, keep defaults (Shopee and WA Status preselected), Next, Create promo: at most 5 taps.
2. Open `/app/studio?step=3` with no prefill: lands on step 1.
3. Open `/app/studio?fromRunId=<finished run>`: lands on step 3 with values restored; browser back goes to step 2 with values kept.
4. Trigger a field refusal (for example a banned claim) and submit from step 3: wizard moves to the owning step and focuses the field.
5. `bun run test:unit`: parity fixtures pass.

## Scenario 3: Beranda and verdict (US3)

1. Demo tenant Beranda: clay header with greeting, credits, brand score (skeleton first), teal next-moment card, continue item, recent results, self-test.
2. Open seeded results with pass, review and refused verdicts: teal, amber and crimson blocks with plain-language counts; sticky Share to WhatsApp and Download pack.
3. New tenant (no photos, kit or runs): 3-item checklist.
4. Compare DevTools network panels before and after: no new endpoint.

## Scenario 4: Remaining seller surfaces (US4)

Walk every seller route in light and dark at both widths; check Riwayat chips, Pustaka switcher and upload primary, loading skeletons, empty and error states, and the demo view-only message on a mutation.

## Scenario 5: Public pages (US5)

Signed out: `/login`, `/no-access`, `/offline`, `/does-not-exist`, a forced error, `/rate/<invalid token>`; panel grammar, one action, language and theme toggles, demo tiles labelled "Demo", no tenant request before sign-in.

## Scenario 6: Ops (US6)

As an operator: every `/ops` route at 1440 px; teal OPS tag, unchanged destinations, 14/20 body, 36 px rows, tabular numbers, teal good and crimson bad in charts.

## Scenario 7: Visual reference set and review (FR-060)

```bash
VISUAL=1 bunx playwright test e2e/visual/screens.spec.ts   # writes test-results/017-visual/
```

Review the 36 captures (9 screens x 2 widths x 2 themes), run impeccable `detect` over the changed UI, and spot check contrast against [design-tokens section 3](contracts/design-tokens.md#3-contrast-pairs-must-hold-wcag-22-aa).

## Scenario 8: Codemod (US7)

```bash
bun scripts/codemods/rename-tokens.ts             # dry run: per-file report, exit 1 while pending
bun scripts/codemods/rename-tokens.ts --write     # apply
bun scripts/codemods/rename-tokens.ts --check     # second run: 0 replacements, exit 0
rg -n "neutral-(bg|fg|stroke)[0-9]|subtle-(hover|pressed|selected)|ease-fluent|appbar-|login-panel-" app components lib   # no output
VISUAL=1 bunx playwright test e2e/visual/screens.spec.ts   # compare with the pre-codemod set: no difference
```

## Phase 2 codemod

Run the token rename (US7, [design-tokens section 4](contracts/design-tokens.md#4-rename-map-phase-2-codemod)) as its own mechanical PR, only after the redesign is committed so the diff contains nothing else.

1. Start from a clean tree on top of the redesign commit (`git status` prints nothing) and capture the `pre-codemod` reference set with `VISUAL=1 bunx playwright test e2e/visual/screens.spec.ts`.
2. Dry run: `bun scripts/codemods/rename-tokens.ts` (same as `--check`). It prints `count  path` per file and exits 1 while changes are pending. Exit 2 means a safety failure and nothing was written: an unmapped `neutral-`, `subtle-`, `appbar-`, `nav-` color, `fluent`, `elevation-`, `glass`, `acrylic`, `brand-gradient`, `login-panel-` or `large-title` token, a removed utility still in use, a merge whose phase 1 values differ, or a duplicate theme variable with conflicting values. Fix the source and rerun.
3. Apply: `bun scripts/codemods/rename-tokens.ts --write`. Scope is `app/`, `components/`, `lib/` and `e2e/` (`*.ts`, `*.tsx`, `*.css`, `*.mjs`, generated API types skipped). `app/globals.css` is restructured too: merge entries (`neutral-bg2` into the full color `canvas`, `neutral-fg1`, `neutral-fg3`, `neutral-stroke1`) keep one definition and drop self aliases, removed tokens lose their definitions, `curve-*` values are inlined, and stale comments are rewritten.
4. Verify: `bun scripts/codemods/rename-tokens.ts --check` reports 0, then run the gates above plus `node scripts/check-i18n.mjs` and a production build, and compare the reference set with `pre-codemod` (no difference expected).
5. Update token names by hand in `.agent/docs/brand-guidelines.md`, `AGENTS.md`, `CLAUDE.md` and `GEMINI.md` (T076); the codemod does not touch docs, `docs/` or `specs/`.
