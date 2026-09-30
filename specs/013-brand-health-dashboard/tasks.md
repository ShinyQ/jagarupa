# Tasks: Brand Health Dashboard

**Input**: Design documents from `/specs/013-brand-health-dashboard/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Per the constitution (XIII), contract tests for every new or changed contract and cross-tenant negative tests (II) are mandatory and included. Other tests are minimal: reducer tests on recorded record fixtures (parser inputs, not a runtime mode) and one live check on `dev`. No mock mode; live checks start no image runs.

**Organization**: Tasks are grouped by user story so each story can be implemented and tested independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: US1 to US9 from spec.md

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Contracts, configuration and skeletons

- [ ] T001 Copy frozen contracts into the repo tree: `contracts/health/{health-snapshot.v1,eval-summary.v1,health-config.v1}.schema.json` and `contracts/health/examples/*` from `specs/013-brand-health-dashboard/contracts/`
- [ ] T002 Merge `specs/013-brand-health-dashboard/contracts/audit-entry.v1.patch.json` into `contracts/audit/audit-entry.v1.schema.json` (actions `rules.precheck_refused`, `health.exported`, `health.ops_viewed`, `health.ops_refused` and their `after` shapes)
- [ ] T003 Merge the 12 paths of `specs/013-brand-health-dashboard/contracts/openapi.health.yaml` into `contracts/openapi/api.snapshot.json` (regenerate from FastAPI after T020 and T073 and diff)
- [ ] T004 [P] Create `services/api/config/health_metrics.yaml` (definitionsVersion `health-1`, fidelity rule ids `SLP-C09`, `PROD-01`, `PROD-02`, `MKT-ALL-04`, `MKT-SHP-04`, safety and refusal sources, platform failure codes, smallN 5, period 7/30/90 max 90 `Asia/Jakarta`, cache 300/900/30/512, maxDocsPerQuery 20000, estimateOverrunPct 20, eval targets per FR-035)
- [ ] T005 [P] Create `services/api/config/value_model.yaml` (version `value-1`, `verified: false`, source note, UMKM baseline IDR 35,000, enterprise baseline labor IDR 330,000 and assisted IDR 80,000)
- [ ] T006 [P] Create `services/api/config/ops_budget.yaml` (platform `budget-jr-dev` USD 150, thresholds 50/80/100, empty `tenants` map)
- [ ] T007 [P] Add `cachetools` to `services/api/pyproject.toml` with `uv add cachetools`
- [ ] T008 [P] Add app settings `PLATFORM_OPS_ALLOWLIST` (web and api) and `OPS_WORKBOOK_URL` (web) to the azd env template and `infra/bicep` app settings for `ca-jr-web` and `ca-jr-api`, and document them in `docs/deployment/00-conventions.md`
- [ ] T009 [P] Add i18n namespaces `health.*`, `healthCard.*`, `ops.*` and the 013 `errors.*` keys (from `contracts/error-codes.md`) to `messages/id.json` and `messages/en.json` with Bahasa first copy

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Query, config, cache, sources, models, access helpers and contract tests that every story needs

**CRITICAL**: No user story work can begin until this phase is complete

- [ ] T010 [P] Contract test `services/api/tests/contract/test_health_contracts.py`: schemas are valid 2020-12, examples validate, no `anyOf`/`oneOf`/`allOf`, tenant shapes contain no `tenantId` property, eval summary has no run id or image URL fields
- [ ] T011 [P] Contract test `services/api/tests/contract/test_health_config.py`: the three config files validate against `contracts/health/health-config.v1.schema.json`; eval targets match FR-035 values
- [ ] T012 [P] Contract test `services/api/tests/contract/test_audit_patch_013.py`: the merged audit schema accepts the 4 new actions and rejects `after` objects with text fields
- [ ] T013 Config loader `services/api/app/health/config.py` (load, validate, expose `definitionsVersion`, value model version, budget)
- [ ] T014 [P] Pydantic response models `services/api/app/health/models.py` matching `contracts/health/health-snapshot.v1.schema.json` and `eval-summary.v1.schema.json` (reader model accepts any `1.x`, ignores unknown properties)
- [ ] T015 `HealthQuery` parse and normalize in `services/api/app/health/query.py` (Asia/Jakarta day bounds, default 30 days, max 90, previous period of equal length, `HEALTH_PERIOD_INVALID`, `HEALTH_FILTER_INVALID`; brand, channel and engine ids validated against the tenant option lists, foreign brand id raises `BRAND_NOT_FOUND`; sub-brand expansion via 012 `parentBrandId`)
- [ ] T016 `HealthCache` in `services/api/app/health/cache.py` (TTLCache keyed `sha256(tenantId|section|canonical query|definitionsVersion)`, single-flight per key, forced refresh allowed only when the last compute is older than 30 s, returns `cached` flag)
- [ ] T017 Tenant-prefixed projected source queries in `services/api/app/health/sources.py` for `run`, `guardian_verdict`, `composed_asset`, `image_generation`, `rule_confirmation`, `credit_balance`, `credit_entry`, usage kinds, `approval_request`, `audit_entry` (refusal and safety actions), `asset_audit_record` ids, `brand`; every function takes `TenantContext` and never a raw tenant id; continuation with `maxDocsPerQuery` cap and `truncated` flag
- [ ] T018 [P] Percentile and rate helpers in `services/api/app/health/reducers/percentiles.py` (nearest rank p50, p90, p95; rate with n, smallN, previous and delta)
- [ ] T019 [P] Telemetry helper `services/api/app/health/telemetry.py` (`jr.health.<section>` spans with `jagarupa.tenant`, `jagarupa.tier`, section, cache hit, record counts, duration, slow warning above 5 s)
- [ ] T020 Thin router skeleton `services/api/app/api/v1/brand_health.py` registering the 9 tenant GET paths with `TenantContext`, error mapping and 20 s per-section timeout (`HEALTH_COMPUTE_TIMEOUT`); add 013 codes to `services/api/app/core/errors.py`
- [ ] T021 Recorded record fixtures for two tenants (UMKM and enterprise, including sub-brand, engine switch, fixed-in-post finding, waiver, refusal, safety discard, incomplete ledger run) in `services/api/tests/fixtures/health/`
- [ ] T022 Cross-tenant harness `services/api/tests/tenancy/test_health_tenancy_base.py` using the 001 recording Cosmos double: asserts every issued query carries the session tenant partition prefix
- [ ] T023 Pre-check refusal audit: `PrecheckRefusalAudit.record(ctx, findings)` in `services/api/app/rules/precheck.py` called when a BLOCKER refuses admission (008 path), writing `rules.precheck_refused` with rule ids, severities and pack versions only; test in `services/api/tests/rules/test_precheck_refusal_audit.py`
- [ ] T024 [P] Web helpers: `lib/health/query-params.ts` (searchParams codec, defaults), `lib/health/format.ts` (Rp via 001 formatter, USD 3 decimals below 1, percent), shared type re-exports in `lib/types/health.ts`
- [ ] T025 [P] Shared UI atoms `components/health/small-n-hint.tsx`, `components/health/section-frame.tsx` (loading skeleton, localized error with retry, "updated at" stamp) and `components/health/metric-definitions-sheet.tsx` (reads definitions from the snapshot and `health.definitions.*` copy)

**Checkpoint**: Foundation ready; user stories can proceed

---

## Phase 3: User Story 1 - Rina sees her brand's health at a glance with filters (Priority: P1) MVP

**Goal**: Console health overview with summary cards, trends, fidelity, refusals, safety, cost per asset, credits, latency and filters

**Independent Test**: Open `/console/health` for Nusantara Prima on `dev`, compare every summary card with direct counts, apply each filter alone and combined

- [ ] T026 [P] [US1] Quality reducer `services/api/app/health/reducers/quality.py` (first-pass loop 0, final all subjects latest attempt, average loops, completed-run rules, daily series, rubric and slop daily means, slop bands, fidelity pass rate excluding non-`generate` subjects)
- [ ] T027 [P] [US1] Refusals reducer `services/api/app/health/reducers/refusals.py` (`g1.blocked` plus `rules.precheck_refused`, rate over refusals plus admitted campaign runs, top rule ids)
- [ ] T028 [P] [US1] Safety reducer `services/api/app/health/reducers/safety.py` (image safety actions, Guardian `safety` gate findings, input gate blocks; dedupe per run and subject; by source and severity)
- [ ] T029 [P] [US1] Cost and credits reducers `services/api/app/health/reducers/cost.py` and `credits.py` (ledger sum per run, per-entry fx from price table version history, incomplete runs, cost per run and per asset made, total; credit balance and entries in period)
- [ ] T030 [P] [US1] Latency reducer `services/api/app/health/reducers/latency.py` (created to ended p50/p95, queue wait p50)
- [ ] T031 [P] [US1] Value reducer `services/api/app/health/reducers/value.py` (assets made per tier, UMKM money saved and enterprise value, floor at zero, model version)
- [ ] T032 [US1] `HealthService.tenant_snapshot` and options in `services/api/app/health/service.py` (concurrent sections, previous period deltas, cache, spans) and wire `GET /api/v1/brand-health` and `/options` in `services/api/app/api/v1/brand_health.py`
- [ ] T033 [P] [US1] Reducer tests `services/api/tests/health/test_quality_cost_reducers.py` on T021 fixtures (expected values listed in the fixture README)
- [ ] T034 [P] [US1] Server Actions `lib/actions/health/get-tenant-health.ts` and `get-options.ts` via `internalFetch` returning `ActionResult`
- [ ] T035 [P] [US1] `components/health/filter-bar.tsx` (period presets, custom range up to 90 days, brand with "hanya brand ini", channel, engine; writes searchParams)
- [ ] T036 [P] [US1] `components/health/summary-row.tsx` (StatCard per metric with n, delta, small-n hint, tone rules: red only for failures, green for success)
- [ ] T037 [P] [US1] `components/health/quality-trends.tsx` and `slop-bands.tsx` (lazy `ChartLine` with 60 and 75 reference lines, `ChartDonut` for bands, sr-only tables)
- [ ] T038 [P] [US1] `components/health/fidelity-card.tsx`, `refusals-card.tsx`, `safety-card.tsx`, `value-tile.tsx` (value labelled "perkiraan" with method sheet)
- [ ] T039 [US1] Page `app/(console)/console/health/page.tsx` (PageContainer, PageHeader with "updated at" and refresh, sections in `section-frame`, empty state linking to the Studio, async searchParams per Next 16 docs in `node_modules/next/dist/docs/`)
- [ ] T040 [US1] Console nav entry "Kesehatan Brand" for all enterprise roles in `lib/nav/` and the four-card health strip on `app/(console)/console/page.tsx` linking to the page

**Checkpoint**: US1 usable and demoable on its own

---

## Phase 4: User Story 2 - Sari drills from top violated rules to runs, assets and audit records (Priority: P1)

**Goal**: Rules table and occurrence drill-down with links

**Independent Test**: Trigger known rules with real runs on `dev`, open the rules table and follow each link

- [ ] T041 [P] [US2] Rules reducer `services/api/app/health/reducers/rules.py` (findings from pre-check, in-loop and final, dedupe by fingerprint per run, severity, pack versions seen, occurrences, runs, fixed-in-post share, confirmations, waivers, previous period delta; occurrence rows with status and link ids from `composed_asset`, `approval_request`, `asset_audit_record`)
- [ ] T042 [US2] Wire `GET /api/v1/brand-health/rules` and `/rules/{ruleId}/occurrences` in `brand_health.py` (pagination 20/50/100, `RULE_NOT_FOUND`)
- [ ] T043 [P] [US2] Reducer test `services/api/tests/health/test_rules_reducer.py` (dedupe, fixed-in-post not a final violation, waived status, BLOCKER never waived)
- [ ] T044 [P] [US2] Server Actions `lib/actions/health/list-rules.ts`, `list-occurrences.ts`
- [ ] T045 [P] [US2] `components/health/rules-table.tsx` (DataTableShell plus PaginationBar, localized rule title from rule messages, severity badge, delta)
- [ ] T046 [US2] Page `app/(console)/console/health/rules/[ruleId]/page.tsx` with `components/health/occurrence-table.tsx` (links to `/console/runs/[id]`, composed asset view, `/console/approvals/[id]`, `/console/audit/[recordId]`; "belum tersedia" for missing links)

**Checkpoint**: US1 and US2 work independently

---

## Phase 5: User Story 3 - Each tenant sees only its own health data (Priority: P1)

**Goal**: Mandatory cross-tenant negative coverage for every health path, cache and export

**Independent Test**: Run the tenancy suite on PR; run the tenancy part of `health_live_check.py` on `dev`

- [ ] T047 [P] [US3] `services/api/tests/tenancy/test_health_cross_tenant.py`: for all 9 tenant paths, tenant A with tenant B brand ids, rule occurrence ids and channel filters gets not found or empty; responses contain no tenant B ids; every query carries tenant A prefix
- [ ] T048 [P] [US3] `services/api/tests/tenancy/test_health_cache_isolation.py`: identical queries from A then B within TTL return each tenant's own values; keys include tenant id; forced refresh of A never evicts B
- [ ] T049 [P] [US3] `services/api/tests/tenancy/test_health_export_scope.py`: export dataset rows contain only the caller tenant's data and write one `health.exported` audit entry in the caller's partition
- [ ] T050 [US3] Tenancy section of `services/api/scripts/health_live_check.py` (as `t-umkm-busari` request a Nusantara Prima brand id and expect `BRAND_NOT_FOUND`; compare option lists)

**Checkpoint**: Tenancy gate green

---

## Phase 6: User Story 4 - The eval tile shows golden-set proof (Priority: P1)

**Goal**: Read and display 016 eval summaries with targets

**Independent Test**: Publish the example summary on `dev`, verify the tile; remove it and verify the empty state

- [ ] T051 [P] [US4] `services/api/app/health/eval_tile.py` (query `tenants` partition `_platform` type `eval_summary`, latest 5 by `completedAt`, skip `failed`, validate with the reader model, skip invalid or other majors with a warning span, targets from config, met or not met, "belum signifikan" when `ciLow` below 0.5)
- [ ] T052 [US4] Wire `GET /api/v1/brand-health/eval` (enterprise only via the tier capability table; UMKM `TIER_NOT_ALLOWED`)
- [ ] T053 [P] [US4] Test `services/api/tests/health/test_eval_tile.py` (valid, partial badge, invalid skipped, newer minor accepted, major 2 skipped, empty)
- [ ] T054 [P] [US4] `services/api/scripts/publish_eval_summary.py` (validate against the schema, `--dry-run`, write and `--delete` in `dev` for testing until 016 publishes)
- [ ] T055 [P] [US4] Server Action `lib/actions/health/get-eval.ts` and `components/health/eval-tile.tsx` (headline values with targets and markers, kappa with raw agreement and n, A/B win rate with 95% interval, per-engine table, history across up to 5 dataset versions, "Belum ada hasil eval" empty state; report link only in the operator variant)
- [ ] T056 [US4] Place the eval tile on `app/(console)/console/health/page.tsx`

**Checkpoint**: Demo "Proof" segment works

---

## Phase 7: User Story 5 - Bu Sari sees a simple health card on her phone (Priority: P2)

**Goal**: Seller home health card

**Independent Test**: Phone profile over throttled 4G, compare values with records, toggle period

- [ ] T057 [US5] `HealthService.seller_card` in `services/api/app/health/service.py` (credits available, assets made by seller approval, final compliance passed of total, money saved, `month` or `30d`, empty flag) and wire `GET /api/v1/brand-health/card`
- [ ] T058 [P] [US5] Server Action `lib/actions/health/get-seller-card.ts`
- [ ] T059 [P] [US5] `components/health/seller-health-card.tsx` (mobile-first, "X dari Y aset lolos pemeriksaan brand", "Hemat sekitar Rp ..." with "perkiraan" tap-to-read method, period toggle, empty message, 44 px targets, no truncation at 360 px in both languages)
- [ ] T060 [US5] Mount the card in `app/(seller)/app/page.tsx` inside Suspense so the home never waits; retry control on failure

---

## Phase 8: User Story 6 - Cost, credits and engines: actual versus estimate (Priority: P2)

**Goal**: Full cost section and per-engine table

**Independent Test**: Runs on two engines on `dev`; compare with ledger entries and image generation records

- [ ] T061 [P] [US6] Extend `reducers/cost.py` with estimate comparison (compared and excluded runs, mean difference percent, overrun share above 20%, fx range) and add `reducers/engines.py` (image attribution by `image_generation.engineId`, run attribution by final `run.image.servedEngine`, fallbacks from `switches`, throttled from `attempts > 1`, render p50/p95, cost per image and run, safety discards, preview flag from `image_engines.yaml`)
- [ ] T062 [US6] Wire `GET /api/v1/brand-health/engines`
- [ ] T063 [P] [US6] Reducer test `services/api/tests/health/test_engines_cost.py` (engine switch attribution, missing estimate excluded, per-entry fx)
- [ ] T064 [P] [US6] Server Action `lib/actions/health/get-engines.ts`, `components/health/cost-section.tsx` (IDR with USD, actual versus estimate, credits consumed, refunded, granted, available, "dari usage ledger" label) and `components/health/engine-table.tsx` (DataTableShell, preview label)
- [ ] T065 [US6] Add the cost section and engine table to `app/(console)/console/health/page.tsx`

---

## Phase 9: User Story 7 - Approvals, turnaround and waivers (Priority: P2)

**Goal**: Approvals section for enterprise tenants

**Independent Test**: Approval requests in several states on `dev`; compare with stored requests and confirmations

- [ ] T066 [P] [US7] `services/api/app/health/reducers/approvals.py` (by state, turnaround submission to final approve or reject in working hours with the 010 calendar, median and p90, overdue at 2 working days, pending ages, first-time-right round 1 without `send_back`, top revision reasons, confirmations and waivers by rule)
- [ ] T067 [US7] Wire `GET /api/v1/brand-health/approvals` (UMKM `TIER_NOT_ALLOWED`)
- [ ] T068 [P] [US7] Reducer test `services/api/tests/health/test_approvals_reducer.py`
- [ ] T069 [P] [US7] Server Action `lib/actions/health/get-approvals.ts` and `components/health/approvals-section.tsx` (links to `/console/approvals/[id]` and audit records for waivers)
- [ ] T070 [US7] Add the approvals section to `app/(console)/console/health/page.tsx`

---

## Phase 10: User Story 9 - MII ops monitor all tenants, quota and budget (Priority: P2)

**Goal**: Operator area with aggregates only, budget, engine quota and the workbook

**Independent Test**: Allowlisted staff account on `dev`; compare tenant rows with tenant dashboards; demo and non-allowlisted refused

- [ ] T071 [US9] Web session flag: set `platformOps` only at Entra staff sign-in when the object id is in `PLATFORM_OPS_ALLOWLIST` (`lib/auth/`, `lib/actions/auth/auth.repository.ts`); never for demo or External ID; `lib/api-client/internal-fetch.ts` adds `X-JR-Platform-Ops: 1` only for `/api/v1/ops/*` when flagged; the 001 "no access yet" page routes allowlisted users without membership to `/ops/health`
- [ ] T072 [US9] `require_platform_ops` and `OperatorHealthService` in `services/api/app/health/ops.py` (header plus api allowlist re-check, `OPS_FORBIDDEN` and `health.ops_refused`; per-tenant snapshots computed per tenant partition and projected to aggregates only; platform and per tier metrics; tenant rows with `quotaUsedPct`; engine quota rows with peak per-minute requests versus configured RPM; budget month-to-date, forecast and threshold state; `health.ops_viewed` audit in `_platform`; cache 900 s)
- [ ] T073 [US9] Router `services/api/app/api/v1/ops_brand_health.py` with the 3 operator GET paths
- [ ] T074 [P] [US9] Test `services/api/tests/tenancy/test_ops_access.py` (non-allowlisted, demo, enterprise Admin, header without allowlist, allowlist without header all refused and audited; allowlisted succeeds)
- [ ] T075 [P] [US9] Test `services/api/tests/health/test_ops_projection.py` (responses contain no brief text, prompts, image refs, finding text, asset links or member ids; schema validation of operator shapes)
- [ ] T076 [P] [US9] Server Actions `lib/actions/ops-health/{get-overview,list-tenants}.ts`
- [ ] T077 [P] [US9] `components/ops/{ops-summary,tier-table,tenant-table,engine-quota-table,budget-card,workbook-link}.tsx` (budget warning at 80%, "dari usage ledger, tagihan dapat berbeda", eval tile operator variant)
- [ ] T078 [US9] Route group `app/(ops)/ops/layout.tsx` (console shell ops variant, no tenant switcher, refuses sessions without the flag with "tidak punya akses") and `app/(ops)/ops/health/page.tsx`
- [ ] T079 [P] [US9] Replace `infra/monitoring/wb-jr.workbook.json` per `contracts/workbook.md` (parameters TimeRange, Tier, Tenant, Engine; rows 1 to 5 from doc 08 queries with attribute-name coalescing)
- [ ] T080 [P] [US9] Workbook lint test `services/api/tests/contract/test_workbook.py` (JSON parses, parameters used, allowed attribute prefixes only)
- [ ] T081 [P] [US9] Postprovision step `infra/hooks/postprovision.d/70_ops_workbook_url.py` writing `OPS_WORKBOOK_URL` to the azd env

---

## Phase 11: User Story 8 - Export the current view (Priority: P3)

**Goal**: CSV, Excel and PDF exports identical to the screen

**Independent Test**: Export each format for a filtered view and compare cells with the screen

- [ ] T082 [US8] `HealthService.export_dataset` and `OperatorHealthService.export_dataset` (sheets summary, trends, engines, rules, approvals, cost; operator sheets platform, tiers, tenants, engines, budget; file base name with tenant slug and period; `health.exported` audit) and wire both export GET paths
- [ ] T083 [P] [US8] Server Actions `lib/actions/health/get-export-dataset.ts` and `lib/actions/ops-health/get-export-dataset.ts`
- [ ] T084 [P] [US8] `lib/health/export.ts` adapter to `exportMultipleToCsv`, `exportMultipleToExcel`, `exportMultipleToPdf` in `lib/export-utils.ts` (localized headers, PDF header with tenant name, period, filters, generation time, estimate labels) and `components/health/export-menu.tsx` on the console and operator pages
- [ ] T085 [P] [US8] Test `services/api/tests/health/test_export_dataset.py` (values equal the snapshot values for the same query; audit entry without values)

---

## Phase 12: Polish and Cross-Cutting Concerns

- [ ] T086 [P] Regenerate and commit `contracts/openapi/api.snapshot.json`; run `tests/contract/test_openapi_snapshot.py`
- [ ] T087 [P] Live check `services/api/scripts/health_live_check.py` (values versus direct Cosmos queries for both demo tenants, eval tile, seller card; measures cold and cached page timings against SC-002 and SC-003 and operator overview timing; no image runs) and add it to the manual `dev` workflow in `.github/workflows/`
- [ ] T088 [P] Extend the Playwright happy path with one console health view and the seller card assertion (no extra image run) in `e2e/`
- [ ] T089 [P] Docs: `docs/deployment/08-observability-and-operations.md` (workbook final, operator view), `docs/architecture/overall-flow.md` (dashboard node sources), `.agent/docs/{architecture,backend}.md` (health slice, operator scope), `.agent/docs/brand-guidelines.md` (health page composition example)
- [ ] T090 i18n parity (`node scripts/check-i18n.mjs`), `bun run typecheck`, `bun run lint`, `uv run ruff check app`, em dash check over the diff
- [ ] T091 Run `specs/013-brand-health-dashboard/quickstart.md` end to end on `dev` and record results in `.agent/memory/`
- [ ] T092 Usability check for SC-005, SC-006 and SC-010 with 3 people on `dev` (buyer questions from the first screen, 2-click audit reach, operator top-3 cost and throttling) and record results in `.agent/memory/`

---

## Dependencies & Execution Order

### Phase Dependencies

- Setup (Phase 1) has no dependencies; Foundational (Phase 2) depends on Setup and blocks all stories.
- US1 (Phase 3) first (MVP). US2, US4, US5, US6, US7 depend only on Foundational and can run in parallel after it; US6 extends `reducers/cost.py` from US1 (T029).
- US3 (Phase 5) runs after the tenant paths it covers exist (T032, T042, T052, T057, T062, T067, T082); T047 can be written first and extended as paths land.
- US9 depends on Foundational and reuses tenant reducers from US1, US6 and US7.
- US8 depends on the sections it exports (US1, US2, US6, US7, US9).
- Polish depends on all desired stories.

### Parallel Opportunities

- T004 to T009 in parallel; T010 to T012, T014, T018, T019, T024, T025 in parallel.
- Reducers T026 to T031 in parallel; web components T035 to T038 in parallel.
- After Foundational, US2, US4, US5, US6, US7 can be staffed in parallel.

## Implementation Strategy

### MVP First

1. Phases 1 and 2, then US1 (overview) and US4 (eval tile) for the demo "Proof".
2. US3 tenancy suite before any merge that exposes tenant paths.
3. Add US2, US6, US7, US5, US9, then US8.

### Notes

- Every task keeps tenant identity from `TenantContext`; no task accepts tenant ids from requests.
- No mock mode; fixtures only feed reducers and the 001 recording double in PR tests.
