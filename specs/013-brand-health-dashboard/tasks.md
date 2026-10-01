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

- [x] T001 Copy frozen contracts into the repo tree: `contracts/health/{health-snapshot.v1,eval-summary.v1,health-config.v1}.schema.json` and `contracts/health/examples/*` from `specs/013-brand-health-dashboard/contracts/`
- [x] T002 Merge `specs/013-brand-health-dashboard/contracts/audit-entry.v1.patch.json` into `contracts/audit/audit-entry.v1.schema.json` (implemented as `contracts/health/audit-actions.v1.schema.json` plus `AUDIT_ACTIONS`, because 010 owns `contracts/audit/` and its entry schema keeps `action` a free string) (actions `rules.precheck_refused`, `health.exported`, `health.ops_viewed`, `health.ops_refused` and their `after` shapes)
- [x] T003 Merge the 11 paths of `specs/013-brand-health-dashboard/contracts/openapi.health.yaml` into `contracts/openapi/api.snapshot.json` (regenerate from FastAPI after T020 and T073 and diff)
- [x] T004 [P] Create `services/api/config/health_metrics.yaml` (definitionsVersion `health-1`, fidelity rule ids `SLP-C09`, `PROD-01`, `PROD-02`, `MKT-ALL-04`, `MKT-SHP-04`, safety and refusal sources, platform failure codes, smallN 5, period 7/30/90 max 90 `Asia/Jakarta`, cache 300/900/30/512, maxDocsPerQuery 20000, estimateOverrunPct 20, eval targets per FR-035)
- [x] T005 [P] Create `services/api/config/value_model.yaml` (version `value-1`, `verified: false`, source note, `baselineIdrPerAsset` IDR 35,000)
- [x] T006 [P] Create `services/api/config/ops_budget.yaml` (platform `budget-jr-dev` USD 150, thresholds 50/80/100, empty `tenants` map)
- [x] T007 [P] Add `cachetools` to `services/api/pyproject.toml` with `uv add cachetools`
- [x] T008 [P] Add app settings `PLATFORM_OPS_ALLOWLIST` (web and api) and `OPS_WORKBOOK_URL` (web) to the azd env template and `infra/bicep` app settings for `ca-jr-web` and `ca-jr-api`, and document them in `docs/deployment/00-conventions.md`
- [x] T009 [P] Add i18n namespaces `health.*`, `healthCard.*`, `ops.*` and the 013 `errors.*` keys (from `contracts/error-codes.md`) to `messages/id.json` and `messages/en.json` with Bahasa first copy

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Query, config, cache, sources, models, access helpers and contract tests that every story needs

**CRITICAL**: No user story work can begin until this phase is complete

- [x] T010 [P] Contract test `services/api/tests/contract/test_health_contracts.py`: schemas are valid 2020-12, examples validate, no `anyOf`/`oneOf`/`allOf`, tenant shapes contain no `tenantId` property, eval summary has no run id or image URL fields
- [x] T011 [P] Contract test `services/api/tests/contract/test_health_config.py`: the three config files validate against `contracts/health/health-config.v1.schema.json`; eval targets match FR-035 values
- [x] T012 [P] Contract test `services/api/tests/contract/test_audit_patch_013.py`: the merged audit schema accepts the 4 new actions and rejects `after` objects with text fields
- [x] T013 Config loader `services/api/app/health/config.py` (load, validate, expose `definitionsVersion`, value model version, budget)
- [x] T014 [P] Pydantic response models `services/api/app/health/models.py` matching `contracts/health/health-snapshot.v1.schema.json` and `eval-summary.v1.schema.json` (reader model accepts any `1.x`, ignores unknown properties)
- [x] T015 `HealthQuery` parse and normalize in `services/api/app/health/query.py` (Asia/Jakarta day bounds, default 30 days, max 90, previous period of equal length, `HEALTH_PERIOD_INVALID`, `HEALTH_FILTER_INVALID`; brand, channel and engine ids validated against the tenant option lists, foreign brand id raises `BRAND_NOT_FOUND`)
- [x] T016 `HealthCache` in `services/api/app/health/cache.py` (TTLCache keyed `sha256(tenantId|section|canonical query|definitionsVersion)`, single-flight per key, forced refresh allowed only when the last compute is older than 30 s, returns `cached` flag)
- [x] T017 Tenant-prefixed projected source queries in `services/api/app/health/sources.py` for `run`, `guardian_verdict`, `composed_asset`, `image_generation`, `rule_confirmation`, `credit_balance`, `credit_entry`, usage kinds, `approval_request`, `audit_entry` (refusal and safety actions), `asset_audit_record` ids, `brand`; every function takes `TenantContext` and never a raw tenant id; continuation with `maxDocsPerQuery` cap and `truncated` flag
- [x] T018 [P] Percentile and rate helpers in `services/api/app/health/reducers/percentiles.py` (nearest rank p50, p90, p95; rate with n, smallN, previous and delta)
- [x] T019 [P] Telemetry helper `services/api/app/health/telemetry.py` (`jr.health.<section>` spans with `jagarupa.tenant`, section, cache hit, record counts, duration, slow warning above 5 s; no tier attribute)
- [x] T020 Thin router skeleton `services/api/app/api/v1/brand_health.py` registering the 8 tenant GET paths with `TenantContext`, error mapping and 20 s per-section timeout (`HEALTH_COMPUTE_TIMEOUT`); add 013 codes to `services/api/app/core/errors.py`
- [x] T021 Recorded record fixtures for two seller tenants (including two brands, engine switch, fixed-in-post finding, seller confirmation, refusal, safety discard, incomplete ledger run) in `services/api/tests/fixtures/health/`
- [x] T022 Cross-tenant harness `services/api/tests/tenancy/test_health_tenancy_base.py` using the 001 recording Cosmos double: asserts every issued query carries the session tenant partition prefix
- [x] T023 Pre-check refusal audit: `PrecheckRefusalAudit.record(ctx, findings)` in `services/api/app/rules/precheck.py` called when a BLOCKER refuses admission (008 path), writing `rules.precheck_refused` with rule ids, severities and pack versions only; test in `services/api/tests/rules/test_precheck_refusal_audit.py` (implemented as `services/api/app/health/precheck_audit.py`, called from `app/campaign/admission.py`; test in `services/api/tests/health/test_precheck_refusal_audit.py` because 008 owns `tests/rules`)
- [x] T024 [P] Web helpers: `lib/health/query-params.ts` (searchParams codec, defaults), `lib/health/format.ts` (Rp via 001 formatter, USD 3 decimals below 1, percent), shared type re-exports in `lib/types/health.ts`
- [x] T025 [P] Shared UI atoms `components/health/small-n-hint.tsx`, `components/health/section-frame.tsx` (loading skeleton, localized error with retry, "updated at" stamp) and `components/health/metric-definitions-sheet.tsx` (reads definitions from the snapshot and `health.definitions.*` copy)

**Checkpoint**: Foundation ready; user stories can proceed

---

## Phase 3: User Story 1 - Bu Sari sees her brand's health on the dashboard, on phone or desktop (Priority: P1) MVP

**Goal**: Seller dashboard (mobile and desktop web) with summary cards, trends, fidelity, refusals, safety, cost per asset, credits, latency and filters

**Independent Test**: Open `/app/health` for `t-umkm-busari` on `dev` at phone and desktop widths, compare every summary card with direct counts, apply each filter alone and combined

- [x] T026 [P] [US1] Quality reducer `services/api/app/health/reducers/quality.py` (first-pass loop 0, final all subjects latest attempt, average loops, completed-run rules, daily series, rubric and slop daily means, slop bands, fidelity pass rate excluding non-`generate` subjects)
- [x] T027 [P] [US1] Refusals reducer `services/api/app/health/reducers/refusals.py` (`g1.blocked` plus `rules.precheck_refused`, rate over refusals plus admitted campaign runs, top rule ids)
- [x] T028 [P] [US1] Safety reducer `services/api/app/health/reducers/safety.py` (image safety actions, Guardian `safety` gate findings, input gate blocks; dedupe per run and subject; by source and severity)
- [x] T029 [P] [US1] Cost and credits reducers `services/api/app/health/reducers/cost.py` and `credits.py` (ledger sum per run, per-entry fx from price table version history, incomplete runs, cost per run and per asset made, total; credit balance and entries in period)
- [x] T030 [P] [US1] Latency reducer `services/api/app/health/reducers/latency.py` (created to ended p50/p95, queue wait p50)
- [x] T031 [P] [US1] Value reducer `services/api/app/health/reducers/value.py` (assets made by seller approval, money saved floored at zero, model version)
- [x] T032 [US1] `HealthService.tenant_snapshot` and options in `services/api/app/health/service.py` (concurrent sections, previous period deltas, cache, spans) and wire `GET /api/v1/brand-health` and `/options` in `services/api/app/api/v1/brand_health.py`
- [x] T033 [P] [US1] Reducer tests `services/api/tests/health/test_quality_cost_reducers.py` on T021 fixtures (expected values listed in the fixture README)
- [x] T034 [P] [US1] Server Actions `lib/actions/health/get-tenant-health.ts` and `get-options.ts` via `internalFetch` returning `ActionResult`
- [x] T035 [P] [US1] `components/health/filter-bar.tsx` (period presets, custom range up to 90 days, brand with "hanya brand ini", channel, engine; writes searchParams)
- [x] T036 [P] [US1] `components/health/summary-row.tsx` (StatCard per metric with n, delta, small-n hint, tone rules: red only for failures, green for success)
- [x] T037 [P] [US1] `components/health/quality-trends.tsx` and `slop-bands.tsx` (lazy `ChartLine` with 60 and 75 reference lines, `ChartDonut` for bands, sr-only tables)
- [x] T038 [P] [US1] `components/health/fidelity-card.tsx`, `refusals-card.tsx`, `safety-card.tsx`, `value-tile.tsx` (value labelled "perkiraan" with method sheet)
- [x] T039 [US1] Page `app/(seller)/app/health/page.tsx` (PageContainer, PageHeader with "updated at" and refresh, sections in `section-frame`, mobile-first single column and multi-column desktop web layout, empty state linking to the Studio, async searchParams per Next 16 docs in `node_modules/next/dist/docs/`)
- [x] T040 [US1] Entry points to the dashboard: "Lihat detail" on the seller health card and a "Kesehatan Brand" item in the seller account menu (desktop web) in `lib/nav/`, without a new bottom navigation destination

**Checkpoint**: US1 usable and demoable on its own

---

## Phase 4: User Story 2 - Bu Sari drills from top violated rules to runs, assets and audit records (Priority: P1)

**Goal**: Rules table and occurrence drill-down with links

**Independent Test**: Trigger known rules with real runs on `dev`, open the rules table and follow each link

- [x] T041 [P] [US2] Rules reducer `services/api/app/health/reducers/rules.py` (findings from pre-check, in-loop and final, dedupe by fingerprint per run, severity, pack versions seen, occurrences, runs, fixed-in-post share, seller confirmations, previous period delta; occurrence rows with status and link ids from `composed_asset` and `asset_audit_record`)
- [x] T042 [US2] Wire `GET /api/v1/brand-health/rules` and `/rules/{ruleId}/occurrences` in `brand_health.py` (pagination 20/50/100, `RULE_NOT_FOUND`)
- [x] T043 [P] [US2] Reducer test `services/api/tests/health/test_rules_reducer.py` (dedupe, fixed-in-post not a final violation, confirmed status, BLOCKER never confirmed)
- [x] T044 [P] [US2] Server Actions `lib/actions/health/list-rules.ts`, `list-occurrences.ts`
- [x] T045 [P] [US2] `components/health/rules-table.tsx` (DataTableShell plus PaginationBar, localized rule title from rule messages, severity badge, delta)
- [x] T046 [US2] Page `app/(seller)/app/health/rules/[ruleId]/page.tsx` with `components/health/occurrence-table.tsx` (links to the seller run detail, composed asset view and audit record view; "belum tersedia" for missing links)

**Checkpoint**: US1 and US2 work independently

---

## Phase 5: User Story 3 - Each tenant sees only its own health data (Priority: P1)

**Goal**: Mandatory cross-tenant negative coverage for every health path, cache and export

**Independent Test**: Run the tenancy suite on PR; run the tenancy part of `health_live_check.py` on `dev`

- [x] T047 [P] [US3] `services/api/tests/tenancy/test_health_cross_tenant.py`: for all 8 tenant paths, tenant A with tenant B brand ids, rule occurrence ids and channel filters gets not found or empty; responses contain no tenant B ids; every query carries tenant A prefix
- [x] T048 [P] [US3] `services/api/tests/tenancy/test_health_cache_isolation.py`: identical queries from A then B within TTL return each tenant's own values; keys include tenant id; forced refresh of A never evicts B
- [x] T049 [P] [US3] `services/api/tests/tenancy/test_health_export_scope.py`: export dataset rows contain only the caller tenant's data and write one `health.exported` audit entry in the caller's partition
- [x] T050 [US3] Tenancy section of `services/api/scripts/health_live_check.py` (as `t-umkm-busari` request a brand id of the second test seller tenant and expect `BRAND_NOT_FOUND`; compare option lists)

**Checkpoint**: Tenancy gate green

---

## Phase 6: User Story 4 - The eval tile shows golden-set proof (Priority: P1)

**Goal**: Read and display 016 eval summaries with targets

**Independent Test**: Publish the example summary on `dev`, verify the tile; remove it and verify the empty state

- [x] T051 [P] [US4] `services/api/app/health/eval_tile.py` (query `tenants` partition `_platform` type `eval_summary`, latest 5 by `completedAt`, skip `failed`, validate with the reader model, skip invalid or other majors with a warning span, targets from config, met or not met, "belum signifikan" when `ciLow` below 0.5)
- [x] T052 [US4] Wire `GET /api/v1/brand-health/eval` for every tenant (platform data only; `reportUrl` removed for tenant callers)
- [x] T053 [P] [US4] Test `services/api/tests/health/test_eval_tile.py` (valid, partial badge, invalid skipped, newer minor accepted, major 2 skipped, empty)
- [x] T054 [P] [US4] `services/api/scripts/publish_eval_summary.py` (validate against the schema, `--dry-run`, write and `--delete` in `dev` for testing until 016 publishes)
- [x] T055 [P] [US4] Server Action `lib/actions/health/get-eval.ts` and `components/health/eval-tile.tsx` (headline values with targets and markers, kappa with raw agreement and n, A/B win rate with 95% interval, per-engine table, history across up to 5 dataset versions, "Belum ada hasil eval" empty state; report link only in the operator variant)
- [x] T056 [US4] Place the eval tile on `app/(seller)/app/health/page.tsx` (not on the home card)

**Checkpoint**: Demo "Proof" segment works

---

## Phase 7: User Story 5 - Bu Sari sees a simple health card on her phone (Priority: P2)

**Goal**: Seller home health card

**Independent Test**: Phone profile over throttled 4G, compare values with records, toggle period

- [x] T057 [US5] `HealthService.seller_card` in `services/api/app/health/service.py` (credits available, assets made by seller approval, final compliance passed of total, money saved, `month` or `30d`, empty flag) and wire `GET /api/v1/brand-health/card`
- [x] T058 [P] [US5] Server Action `lib/actions/health/get-seller-card.ts`
- [x] T059 [P] [US5] `components/health/seller-health-card.tsx` (mobile-first, "X dari Y aset lolos pemeriksaan brand", "Hemat sekitar Rp ..." with "perkiraan" tap-to-read method, period toggle, "Lihat detail" link to `/app/health`, empty message, 44 px targets, no truncation at 360 px in both languages)
- [x] T060 [US5] Mount the card in `app/(seller)/app/page.tsx` inside Suspense so the home never waits; retry control on failure

---

## Phase 8: User Story 6 - Cost, credits and engines: actual versus estimate (Priority: P2)

**Goal**: Full cost section and per-engine table

**Independent Test**: Runs on two engines on `dev`; compare with ledger entries and image generation records

- [x] T061 [P] [US6] Extend `reducers/cost.py` with estimate comparison (compared and excluded runs, mean difference percent, overrun share above 20%, fx range) and add `reducers/engines.py` (image attribution by `image_generation.engineId`, run attribution by final `run.image.servedEngine`, fallbacks from `switches`, throttled from `attempts > 1`, render p50/p95, cost per image and run, safety discards, preview flag from `image_engines.yaml`)
- [x] T062 [US6] Wire `GET /api/v1/brand-health/engines`
- [x] T063 [P] [US6] Reducer test `services/api/tests/health/test_engines_cost.py` (engine switch attribution, missing estimate excluded, per-entry fx)
- [x] T064 [P] [US6] Server Action `lib/actions/health/get-engines.ts`, `components/health/cost-section.tsx` (IDR with USD, actual versus estimate, credits consumed, refunded, granted, available, "dari usage ledger" label) and `components/health/engine-table.tsx` (DataTableShell, preview label)
- [x] T065 [US6] Add the cost section and engine table to `app/(seller)/app/health/page.tsx`

---

## Phase 9: User Story 7 (removed)

Removed by descope (2026-09-30): T066, T067, T068, T069, T070 (approvals, turnaround and waivers).

---

## Phase 10: User Story 9 - MII ops monitor all tenants, quota and budget (Priority: P2)

**Goal**: Operator area with aggregates only, budget, engine quota and the workbook

**Independent Test**: Allowlisted staff account on `dev`; compare tenant rows with tenant dashboards; demo and non-allowlisted refused

- [x] T071 [US9] Web session flag: set `platformOps` only at Entra ID sign-in when the object id is in `PLATFORM_OPS_ALLOWLIST` (`lib/auth/`, `lib/actions/auth/auth.repository.ts`); never for demo sessions; `lib/api-client/internal-fetch.ts` adds `X-JR-Platform-Ops: 1` only for `/api/v1/ops/*` when flagged; an operator not on the seller allowlist is routed from the 001 "no access yet" page to `/ops/health`
- [x] T072 [US9] `require_platform_ops` and `OperatorHealthService` in `services/api/app/health/ops.py` (header plus api allowlist re-check, `OPS_FORBIDDEN` and `health.ops_refused`; per-tenant snapshots computed per tenant partition (enumerated server-side from `tenants`) and projected to aggregates only; platform totals; tenant rows with `quotaUsedPct` and plan filter; engine quota rows with peak per-minute requests versus configured RPM; budget month-to-date, forecast and threshold state; `health.ops_viewed` audit in `_platform`; cache 900 s)
- [x] T073 [US9] Router `services/api/app/api/v1/ops_brand_health.py` with the 3 operator GET paths
- [x] T074 [P] [US9] Test `services/api/tests/tenancy/test_ops_access.py` (non-allowlisted, demo, tenant owner, header without allowlist, allowlist without header all refused and audited; allowlisted succeeds)
- [x] T075 [P] [US9] Test `services/api/tests/health/test_ops_projection.py` (responses contain no brief text, prompts, image refs, finding text, asset links or member ids; schema validation of operator shapes)
- [x] T076 [P] [US9] Server Actions `lib/actions/ops-health/{get-overview,list-tenants}.ts`
- [x] T077 [P] [US9] `components/ops/{ops-summary,tenant-table,engine-quota-table,budget-card,workbook-link}.tsx` (budget warning at 80%, "dari usage ledger, tagihan dapat berbeda", eval tile operator variant with report link)
- [x] T078 [US9] Route group `app/(ops)/ops/layout.tsx` (desktop ops shell, no tenant switcher, refuses sessions without the flag with "tidak punya akses") and `app/(ops)/ops/health/page.tsx`
- [x] T079 [P] [US9] Replace `infra/monitoring/wb-jr.workbook.json` per `contracts/workbook.md` (parameters TimeRange, Tenant, Engine; rows 1 to 5 from doc 08 queries with attribute-name coalescing; no tier parameter)
- [x] T080 [P] [US9] Workbook lint test `services/api/tests/contract/test_workbook.py` (JSON parses, parameters used, allowed attribute prefixes only)
- [x] T081 [P] [US9] Postprovision step `infra/hooks/postprovision.d/70_ops_workbook_url.py` writing `OPS_WORKBOOK_URL` to the azd env

---

## Phase 11: User Story 8 - Export the current view (Priority: P3)

**Goal**: CSV, Excel and PDF exports identical to the screen

**Independent Test**: Export each format for a filtered view and compare cells with the screen

- [x] T082 [US8] `HealthService.export_dataset` and `OperatorHealthService.export_dataset` (sheets summary, trends, engines, rules, cost; operator sheets platform, tenants, engines, budget; file base name with tenant slug and period; `health.exported` audit) and wire both export GET paths
- [x] T083 [P] [US8] Server Actions `lib/actions/health/get-export-dataset.ts` and `lib/actions/ops-health/get-export-dataset.ts`
- [x] T084 [P] [US8] `lib/health/export.ts` adapter to `exportMultipleToCsv`, `exportMultipleToExcel`, `exportMultipleToPdf` in `lib/export-utils.ts` (localized headers, PDF header with tenant name, period, filters, generation time, estimate labels) and `components/health/export-menu.tsx` on the console and operator pages
- [x] T085 [P] [US8] Test `services/api/tests/health/test_export_dataset.py` (values equal the snapshot values for the same query; audit entry without values)

---

## Phase 12: Polish and Cross-Cutting Concerns

- [x] T086 [P] Regenerate and commit `contracts/openapi/api.snapshot.json`; run `tests/contract/test_openapi_snapshot.py`
- [x] T087 [P] Live check `services/api/scripts/health_live_check.py` (values versus direct Cosmos queries for `t-umkm-busari` and a second test seller tenant, eval tile, seller card; measures cold and cached page timings against SC-002 and SC-003 and operator overview timing; no image runs) and add it to the manual `dev` workflow in `.github/workflows/` (api script done; the manual workflow is owned by the infra task)
- [x] T088 [P] Extend the Playwright happy path with the seller card and one seller dashboard view at phone and desktop widths (no extra image run) in `e2e/`
- [x] T089 [P] Docs: `docs/deployment/08-observability-and-operations.md` (workbook final, operator view), `docs/architecture/overall-flow.md` (dashboard node sources), `.agent/docs/{architecture,backend}.md` (health slice, operator scope), `.agent/docs/brand-guidelines.md` (health page composition example)
- [x] T090 i18n parity (`node scripts/check-i18n.mjs`), `bun run typecheck`, `bun run lint`, `uv run ruff check app`, em dash check over the diff
- [ ] T091 (needs-azure, #72) Run `specs/013-brand-health-dashboard/quickstart.md` end to end on `dev` and record results in `.agent/memory/`
- [ ] T092 (needs-azure, #73) Usability check for SC-005, SC-006 and SC-010 with 3 people on `dev` (buyer questions from the first screen, 2-click audit reach, operator top-3 cost and throttling) and record results in `.agent/memory/`

---

## Dependencies & Execution Order

### Phase Dependencies

- Setup (Phase 1) has no dependencies; Foundational (Phase 2) depends on Setup and blocks all stories.
- US1 (Phase 3) first (MVP). US2, US4, US5, US6 depend only on Foundational and can run in parallel after it; US6 extends `reducers/cost.py` from US1 (T029).
- US3 (Phase 5) runs after the tenant paths it covers exist (T032, T042, T052, T057, T062, T082); T047 can be written first and extended as paths land.
- US9 depends on Foundational and reuses tenant reducers from US1 and US6.
- US8 depends on the sections it exports (US1, US2, US6, US9).
- Polish depends on all desired stories.

### Parallel Opportunities

- T004 to T009 in parallel; T010 to T012, T014, T018, T019, T024, T025 in parallel.
- Reducers T026 to T031 in parallel; web components T035 to T038 in parallel.
- After Foundational, US2, US4, US5, US6 can be staffed in parallel.

## Implementation Strategy

### MVP First

1. Phases 1 and 2, then US1 (overview) and US4 (eval tile) for the demo "Proof".
2. US3 tenancy suite before any merge that exposes tenant paths.
3. Add US2, US6, US5, US9, then US8.

### Notes

- Every task keeps tenant identity from `TenantContext`; no task accepts tenant ids from requests.
- No mock mode; fixtures only feed reducers and the 001 recording double in PR tests.

---

## Phase 13: Convergence

- [x] T093 [US1] Add the safety events drill-down to runs: expose the deduplicated `(source, runId, subject, severity)` events from `services/api/app/health/reducers/safety.py` through a tenant-scoped, paginated (20/50/100) read (additive `GET /api/v1/brand-health/safety/events` with the same filters, or an additive optional field in the snapshot, reflected in `contracts/health/health-snapshot.v1.schema.json`, `openapi.health.yaml` and `contracts/openapi/api.snapshot.json`), a Server Action in `lib/actions/health/`, and links from `components/health/safety-card.tsx` (per source and severity) to a list whose rows open the seller run detail; add the path to `services/api/tests/tenancy/test_health_cross_tenant.py` and a reducer test for the run listing; Bahasa first copy in `messages/{id,en}.json` per FR-018 (partial)
- [x] T094 [P] Create `services/api/scripts/validate_health_config.py` (runnable as `uv run python -m scripts.validate_health_config`, validates `health_metrics.yaml`, `value_model.yaml` and `ops_budget.yaml` against `contracts/health/health-config.v1.schema.json` via `app/health/config.py`, non-zero exit with the failing path on error) and a small test in `services/api/tests/contract/test_health_config.py` that invokes it, per plan: scripts and quickstart step 2 (missing)
- [x] T095 Operator audit page for 010 T085, closes #70: Server Actions (after the rebase on 016: `lib/actions/audit/ops-audit.actions.ts`, `listOpsAuditRecords`, `getOpsAuditRecord`, `verifyOpsAuditChain`, `exportOpsAudit`, through the 016 `opsJson` guard) over `/api/v1/ops/audit/{tenantId}/*`, `app/(ops)/ops/audit/page.tsx` (tenant picked from the operator tenant list) and `app/(ops)/ops/audit/[tenantId]/[recordId]/page.tsx` reusing `components/audit/*` with tenant-bound actions, "Audit" in the operator nav (`lib/nav/ops-menu.ts`, `components/ops/ops-nav.tsx`) and an audit link per row in `components/ops/tenant-table.tsx`; copy under `audit.ops.*` (016) and `ops.audit.*` in `messages/{id,en}.json`
