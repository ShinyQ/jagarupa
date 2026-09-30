# Tasks: Campaign Planner

**Input**: Design documents from `/specs/014-campaign-planner/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md

**Tests**: Per the constitution (XIII), contract tests for every new or changed contract and cross-tenant negative tests (II) are mandatory and included. Other tests are minimal: occurrence resolver, dispatcher (fake clock with the 001 recording Cosmos double) and series check metric tests on fixture inputs, plus one live test on `dev` run only on manual dispatch. No mock mode; PR checks start no image runs and the e2e adds none.

**Organization**: Tasks are grouped by user story so each story can be implemented and tested independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: US1 to US7 from spec.md

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Contracts in the repo tree, configuration data, i18n namespaces.

- [x] T001 Copy frozen contracts into the repo tree: `contracts/planner/{moment-calendar.v1,calendar-view.v1,campaign-plan.v1,plan-estimate.v1,series-check.v1,planner-settings.v1,custom-moment.v1}.schema.json` and `contracts/planner/examples/*` from `specs/014-campaign-planner/contracts/`
- [x] T002 Merge `specs/014-campaign-planner/contracts/campaign-brief.v1.patch.json` into `contracts/campaign/campaign-brief.v1.schema.json` (occasion enum `twin_9_9`, `twin_10_10`, `local_event`; `occasionLabel`; `candidateCount`)
- [x] T003 [P] Merge `specs/014-campaign-planner/contracts/notification.v1.patch.json` into `contracts/approval/notification.v1.schema.json` and `specs/014-campaign-planner/contracts/audit-entry.v1.patch.json` into `contracts/audit/audit-entry.v1.schema.json` (010 not merged: base `contracts/approval` and `contracts/audit` schemas absent; patches kept in `contracts/planner/patches/` and merged in-memory by the contract tests once they exist)
- [x] T004 Merge the 20 operations of `specs/014-campaign-planner/contracts/openapi.planner.yaml` into `contracts/openapi/api.snapshot.json` (regenerate from FastAPI after T024 and diff)
- [x] T005 [P] Create `services/api/config/moment_calendar.yaml` (version `2026.10.1`) with Gajian, 9.9, 10.10, 11.11, 12.12, Natal, Tahun Baru, 17 Agustus (fixed or monthly window), Imlek, Ramadan, Lebaran, Nyepi (`configured`, provinces `ID-BA` for Nyepi); enter 2026 and 2027 configured dates only from the SKB 3 Menteri decree or Kemenag announcements with `source` notes and honest `verified` flags, leaving `dates: []` where no official or planned source exists (research R2)
- [x] T006 [P] Create `services/api/config/planner.yaml` with the defaults in data-model section 10 (limits, demo caps, dispatch, schedule, reminders, series check weights and thresholds, estimate concurrency)
- [x] T007 [P] Add i18n namespaces `planner.*`, `moments.*` (name and hint keys for every calendar moment), `notifications.planner.*` and the 014 `errors.*` keys from `contracts/error-codes.md` to `messages/id.json` and `messages/en.json`, Bahasa first, casual seller register
- [x] T008 [P] Add `occasion` labels for `twin_9_9`, `twin_10_10`, `local_event` to the 006 `services/api/config/brief_catalog.yaml` and their `campaign.occasion.*` message keys

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Contract tests, models, calendar loader, repository, additive hooks in 001, 006 and 010, router skeleton, tenancy harness.

**CRITICAL**: No user story work can begin until this phase is complete.

- [x] T009 [P] Contract test `services/api/tests/contract/test_planner_contracts.py`: all 014 schemas valid 2020-12, examples validate (plan example against the merged brief), no `anyOf`/`oneOf`/`allOf`, no `tenantId` property in planner shapes
- [x] T010 [P] Contract test `services/api/tests/contract/test_brief_patch_014.py`: merged CampaignBrief accepts every 006, 008, 010, 011 and 014 example; `candidateCount` only 1, 2, 4; `POST /api/v1/runs` request schema in the snapshot has no plan linkage field
- [x] T011 [P] Contract test `services/api/tests/contract/test_notification_audit_patch_014.py`: merged notification schema accepts 010 and 014 examples; merged audit schema accepts the 4 `plan.*` actions and rejects `after` objects with free-text fields
- [x] T012 [P] Contract test `services/api/tests/contract/test_no_new_run_events_014.py`: the run event enum in `contracts/events/run-event.v1.schema.json` is unchanged by this feature (FR-030)
- [x] T013 [P] Calendar validator `services/api/scripts/validate_moment_calendar.py` (schema plus rule checks: fixed needs month and day, monthly window needs start and end day, configured needs unique years, regional needs provinces, unique ids, occasion in the merged brief enum) and CI test `services/api/tests/contract/test_moment_calendar_data.py` running it on `config/moment_calendar.yaml`; planner config check in `services/api/tests/contract/test_planner_config.py`
- [x] T014 Calendar loader `services/api/app/planner/calendar.py` (load and validate at startup; on failure the api readiness probe fails so the previous Container Apps revision keeps serving (FR-005); expose `version`)
- [x] T015 [P] Pydantic models `services/api/app/planner/models.py` (Plan, PlanItem, SeriesLook, Occurrence, PlanEstimate, SeriesCheck, PlannerSettings, CustomMoment, PlanCreate, PlanPatch, ConfirmRequest) matching the schemas
- [x] T016 Repository `services/api/app/planner/repository.py`: `campaign_plan` docs in `jr/runs` with `If-Match` etag writes (`PLAN_STALE`), list by tenant, system query for active due plans (`nextDueAt`), `planner_settings` and `custom_moment` in `jr/tenants`; every tenant function takes `TenantContext`, never a raw tenant id
- [x] T017 Additive 006 admission hook in `services/api/app/campaign/admission.py`: `origin` and server-only `PlanLink` stored as `campaign.plan` on the run and in the 006 audit record (FR-054); `occasionLabel` G1 screening and required for `local_event`; the HTTP `POST /api/v1/runs` path ignores and rejects any plan linkage (FR-048)
- [x] T018 Additive 006 render plan change in `services/api/app/campaign/plan.py`: honor `candidateCount` capped at profile `nDefault`, still reduced by FR-038; N = 1 skips pick (existing FR-039 path); test `services/api/tests/campaign/test_candidate_count.py`
- [x] T019 [P] Additive 001 run terminal callback registry in `services/api/app/runs/service.py` (`register_terminal_callback`, called after terminal event and settlement, errors isolated and logged)
- [x] T020 [P] Additive 010 notifications in `services/api/app/approval/notifications.py`: kinds `moment_upcoming`, `plan_items_waiting`, `plan_item_attention`, optional `planId`, `momentId`, `itemId`, `create_if_absent(notification_id, ...)` idempotent by deterministic id (010 not merged: implemented as the `notifications` port in `app/planner/ports.py` with deterministic ids; 010 registers its NotificationService)
- [x] T021 [P] Audit writers for `plan.confirmed`, `plan.edited`, `plan.cancelled`, `plan.item_cancelled` via the 010 `AuditService` in `services/api/app/planner/audit.py` (audit writes go through the 001 `AuditWriter` with the 4 actions added to `AUDIT_ACTIONS`)
- [x] T022 [P] Telemetry helper `services/api/app/planner/telemetry.py` (`jr.planner.*` spans with `jagarupa.tenant`, `jagarupa.plan`, `jagarupa.run`, outcome, counts, duration; redaction of brief text, custom moment names and labels)
- [x] T023 Add planner error codes from `contracts/error-codes.md` to `services/api/app/core/errors.py`
- [x] T024 Thin router skeleton `services/api/app/api/v1/planner.py` registering the 20 operations with `TenantContext`, `If-Match` handling and error mapping; register in the app
- [x] T025 Cross-tenant harness `services/api/tests/tenancy/test_planner_tenancy_base.py` using the 001 recording Cosmos double: every tenant query carries the session tenant partition prefix; foreign ids raise the not-found codes
- [x] T026 [P] Web types `lib/types/planner.ts` (generated from OpenAPI and schemas) and helpers `lib/planner/format.ts` (dates per locale and time zone, Rp via the 001 formatter, state labels)
- [x] T027 [P] Seller nav entry "Rencana" in `lib/nav/` and route shell `app/(seller)/app/planner/layout.tsx` (PageContainer, PageHeader)
- [x] T028 Demo allowlist extension in `lib/demo/demo.config.ts` for the planner operations in research R15 (POST plans; PATCH and DELETE plans/{id}; POST estimate, precheck, confirm, cancel; POST items start-now, cancel, retry) and a test in the existing demo policy test file for allowed and refused (settings, custom moments) paths

**Checkpoint**: Foundation ready; user stories can proceed.

---

## Phase 3: User Story 1 - See the selling calendar for this month or quarter (Priority: P1) MVP

**Goal**: Month and quarter calendar of moments from the versioned data, in the tenant time zone, mobile agenda and desktop grid, Bahasa first.

**Independent Test**: Open `/app/planner` as `t-umkm-busari` at 360 px; month and quarter lists match the calendar version; "perkiraan" and "Tanggal belum ditetapkan" labels; English toggle (quickstart Scenario 1).

- [x] T029 [US1] Occurrence resolver `services/api/app/planner/occurrences.py` (fixed, monthly window with month offset, configured per year, unset years, regional by province, deterministic `occurrenceId`, lead start, latest start with approval buffer, `zoneinfo` time zones, year boundary)
- [x] T030 [P] [US1] Resolver tests `services/api/tests/planner/test_occurrences.py` on a fixture calendar (fixed, payday across months, configured verified and unverified, missing year, Bali province, Makassar and Jayapura time zones, December to February quarter)
- [x] T031 [US1] Settings service `services/api/app/planner/settings.py` (defaults when absent, PUT with etag, demo refused `DEMO_READ_ONLY`) and wire `GET /api/v1/planner/calendar`, `GET|PUT /api/v1/planner/settings` in `services/api/app/api/v1/planner.py` (`coveredByPlan` from active plans; `PLANNER_PERIOD_INVALID`)
- [x] T032 [P] [US1] Server Actions `lib/actions/planner/{get-calendar,get-settings,save-settings}.ts` via `internalFetch` returning `ActionResult`
- [x] T033 [P] [US1] Components `components/planner/{moment-agenda,month-grid,moment-chip,occurrence-sheet,period-toggle}.tsx` (agenda grouped by week under 768 px, month grid above, labels, lead-time hints, covered indicator, empty states "Belum ada momen bulan ini", no shadows, gradients or sparkle icons)
- [x] T034 [US1] Page `app/(seller)/app/planner/page.tsx` (month default, quarter toggle, navigation up to 12 months ahead, select occurrences to start a plan) and settings page `app/(seller)/app/planner/settings/page.tsx` (time zone, province, reminders toggle)

**Checkpoint**: Calendar usable on its own.

---

## Phase 4: User Story 2 - Create a plan of drafts with a total estimate (Priority: P1)

**Goal**: Wizard from moments, products and channels to a draft plan with per-item briefs, estimate, pre-check and confirmation without generating.

**Independent Test**: Quickstart Scenario 2: 2 items, estimate totals equal the sum of 006 estimates for N = 1, BLOCKER disables confirm, confirm creates no run and no reservation, audit `plan.confirmed`.

- [x] T035 [US2] Item brief builder `services/api/app/planner/briefs.py` (occasion mapping including `local_event` and label, goal default, promo period from the selling window, series look fields, `styleMemory: false`, `candidateCount: 1`, brand default languages; validation against the merged brief and 006 FR-001 to FR-005 rules; product readiness and engine allowance marks)
- [x] T036 [US2] Series look proposal in `services/api/app/planner/briefs.py` (brand default preset from 004; up to 2 references from 011 `find_similar_assets` scope `approved`; allowed engine and fallback default from 005 tenant settings) (011 `find_similar_assets` via the `style_refs` port; default proposes none)
- [x] T037 [US2] `PlanService.create`, `get`, `list`, `delete_draft` in `services/api/app/planner/service.py` (limits 24 items, 3 active plans, demo 3 and 1, duplicate occurrence and product refused, `MOMENT_DATE_UNSET`, `MOMENT_OUT_OF_PERIOD`, duplicate-across-plans notice) and wire `GET|POST /plans`, `GET|DELETE /plans/{planId}`
- [x] T038 [US2] Estimator `services/api/app/planner/estimate.py` (in-process 006 estimate per item with concurrency 6, totals, coverage in dispatch order against the ledger balance, `estimateKey` hash of price table version, engine resolution and brief hashes, expected minutes) and wire `POST /plans/{planId}/estimate`
- [x] T039 [US2] Pre-check `services/api/app/planner/precheck.py` (G1 on free-text fields and occasion label, 008 pre-check per item, findings stored by brief hash, fail closed `PLAN_PRECHECK_UNAVAILABLE`) and wire `POST /plans/{planId}/precheck`
- [x] T040 [US2] `PlanService.confirm` (current estimate key, no BLOCKER, MAJOR confirmed per item, items ready, balance covers the earliest item or `PLAN_CREDITS_INSUFFICIENT` 402, states to `scheduled` with windows, `nextDueAt`, audit `plan.confirmed`; no reservation and no run) and wire `POST /plans/{planId}/confirm`
- [x] T041 [P] [US2] Service tests `services/api/tests/planner/test_plan_create_confirm.py` with the recording double (limits, estimate staleness, coverage math, confirm creates no ledger entry and no run)
- [x] T042 [P] [US2] Server Actions `lib/actions/planner/{list-plans,create-plan,get-plan,delete-plan,estimate-plan,precheck-plan,confirm-plan}.ts`
- [x] T043 [P] [US2] Components `components/planner/{wizard-steps,series-look-card,item-card,item-brief-sheet,estimate-summary,coverage-note,precheck-list}.tsx` (reuse 006 product picker, channel picker, claims field, regulated toggles and estimate formatting; sticky action bar; per-item issues with actions)
- [x] T044 [US2] Page `app/(seller)/app/planner/new/page.tsx` (steps: moments, products, channels, look, review and confirm; at most 6 steps from calendar to confirmed plan)

**Checkpoint**: Plans can be created and confirmed with full cost visibility.

---

## Phase 5: User Story 3 - Background batch generation inside quota and credits (Priority: P1)

**Goal**: Dispatcher admits due items one at a time through 006 admission; per-item credits; progress via existing run events.

**Independent Test**: Quickstart Scenario 3 (manual, 1 image run) plus dispatcher tests with a fake clock.

- [x] T045 [US3] `PlanDispatcher` in `services/api/app/planner/dispatcher.py` (lifespan task, tick 60 s, due query, global in-flight cap from the run registry, tenant idle check across all run kinds, owner `TenantContext` re-resolution with suspended tenant stop, ordering, etag claim with attempt and token, `CampaignAdmission.admit(origin="plan")`, refuse admission with `PLAN_ESTIMATE_CHANGED` when the current item maximum credits exceed the confirmed item estimate (FR-023), mapping to `queued`, `waiting_credits`, `needs_attention`, stale claim release, `nextDueAt` recompute, `missed` after latest start; extra tick triggered by the run terminal callback (FR-027))
- [x] T046 [US3] Reconciler `services/api/app/planner/reconcile.py` (terminal callback: `ready` when a result exists, retry once for `SYSTEM_RESTART` and transient 005 codes, `needs_attention` for safety and content refusals and second failures, `cancelled`; tick reconciliation of run and 010 approval states; calendar version drift: re-resolve occurrences of unstarted items by moment id and year when `calendarVersion` differs, recompute windows, add `MOMENT_DATE_UPDATED` or mark `MOMENT_REMOVED` items `needs_attention` (FR-006); plan `completed` rule; plan totals from ledger entries on read (FR-031); attention notifications via T020)
- [x] T047 [US3] `PlanService.start_now` and wire `POST /plans/{planId}/items/{itemId}/start-now`
- [x] T048 [P] [US3] Dispatcher tests `services/api/tests/planner/test_dispatcher.py` (fake clock and recording double: estimate increase blocks admission with `PLAN_ESTIMATE_CHANGED`, calendar version drift recomputes windows, one item per tenant, idle rule with a Studio run present, global cap 1, fair ordering across 3 tenants, idempotent claim under double tick, waiting credits resume and missed, retry once after `SYSTEM_RESTART`, suspended tenant skipped, no admission without the owner's context)
- [x] T049 [P] [US3] Components `components/planner/{plan-progress,live-item-panel}.tsx` (state chips with Bahasa labels, totals row with StatCard, live timeline of the running item via `lib/hooks/use-run-events.ts` and the 006 compact timeline renderers, 15 s refresh while active, stored summary when events expired)
- [x] T050 [US3] Page `app/(seller)/app/planner/[planId]/page.tsx` (items grouped by moment, states, attention reasons with actions, "Buat sekarang")
- [x] T051 [P] [US3] Server Action `lib/actions/planner/start-item-now.ts`
- [x] T052 [US3] Live test `services/api/tests/live/test_planner_live.py` (manual dispatch only: 1-item plan, start now, one run with plan linkage and reservation for that item, terminal item state; reuses the single quota-safe image run budget) (live run on `dev` pending app deploy, see needs-azure issue)

**Checkpoint**: MVP complete (US1 to US3).

---

## Phase 6: User Story 4 - Series look and sameness check (Priority: P2)

**Goal**: Shared look recipe on every item and an advisory, code-only series check.

**Independent Test**: Series check on fixture base images and fingerprints: score, metrics, near-duplicate pair flagged; item briefs carry the same look.

- [x] T053 [US4] Series look apply and change rules in `services/api/app/planner/service.py` (applies to unstarted items only, `SERIES_LOOK_CHANGED` notice, pinned reference validation and `STYLE_REF_DROPPED` notice, preset fallback `PRESET_FALLBACK`)
- [x] T054 [US4] `SeriesCheckService` in `services/api/app/planner/series_check.py` (base image of each item's latest attempt via tenant-scoped storage, 007 fingerprints with local pHash fallback, dominant colors and CIEDE2000 spread, L* brightness and contrast spread, weights from `planner.yaml`, near-duplicates cosine at least 0.92 and hash distance at most 10, cache by input hash on the plan) and wire `GET /plans/{planId}/series-check` (007 fingerprints via the `fingerprints` port; default local pHash)
- [x] T055 [P] [US4] Metric tests `services/api/tests/planner/test_series_check.py` on small fixture images (identical look, different grade, near-duplicate pair, missing embedding)
- [x] T056 [P] [US4] Server Action `lib/actions/planner/{get-series-check,retry-item}.ts` and component `components/planner/series-check-card.tsx` (score, "Seragam" or "Kurang seragam", metric breakdown, advice label, "Terlalu mirip" pairs with "Buat ulang")
- [x] T057 [US4] `PlanService.retry_item` ("Buat ulang": requires a fresh item estimate shown and confirmed in the UI, stores it as the item's confirmed estimate, new attempt with origin `recreate`, scheduled immediately; also re-confirms items in `PLAN_ESTIMATE_CHANGED`) and wire `POST /plans/{planId}/items/{itemId}/retry` (FR-035, FR-023)

---

## Phase 7: User Story 5 - Review and approve each item, reminders (Priority: P2)

**Goal**: Per-item 010 approval with plan navigation, revision linkage, in-app reminders.

**Independent Test**: One finished item shows under "Siap dicek", approval updates it; reminder job creates each reminder once (quickstart Scenarios 3 and 5).

- [x] T058 [US5] Revision linkage in `services/api/app/campaign/admission.py`: `revisionOf` approval of a run with `campaign.plan` copies the link with `origin=revision`; item shows latest attempt (FR-039); test in `services/api/tests/planner/test_revision_link.py`
- [x] T059 [US5] Review navigation: `components/planner/review-nav.tsx` and a `planId` query on the 010 approval screen to show next and previous "Siap dicek" items of the plan; no approve-all anywhere
- [x] T060 [US5] `ReminderJob` in `services/api/app/planner/reminders.py` (tick-driven after 08:00 local, `moment_upcoming` at 14 days when reminders are on and no active item covers the occurrence, `plan_items_waiting` at 3 days for `ready` items, deterministic ids, params without custom names) and operator script `services/api/scripts/run_planner_reminders.py` (dev only)
- [x] T061 [P] [US5] Reminder tests `services/api/tests/planner/test_reminders.py` (offsets, local time, dedupe on rerun, reminders off, custom moment title uses the generic key)
- [x] T062 [P] [US5] Notification rendering for the 3 new kinds in the 010 notification list component (links to planner with the occurrence preselected, or to the plan "Siap dicek") (010 list absent: `components/planner/planner-notification.tsx` ready for 010 to mount)

---

## Phase 8: User Story 6 - Edit or cancel a plan with refunds (Priority: P2)

**Goal**: Safe edits with optimistic concurrency, item and plan cancellation through 006/001 settlement.

**Independent Test**: Quickstart Scenario 4: running item cancelled with refund, unstarted items cancelled without ledger entries, refunded amount equals the ledger, audit entries.

- [x] T063 [US6] `PlanService.patch` (edit, reschedule and remove editable items, add items as drafts needing confirm of the added estimate, name and series look, `PLAN_ITEM_NOT_EDITABLE`, `PLAN_STALE`, audit `plan.edited`) and wire `PATCH /plans/{planId}`
- [x] T064 [US6] `PlanService.cancel_item` and `cancel` (unstarted to `cancelled`; queued and running via the 006/001 cancellation; finished untouched; plan read-only; totals from ledger; audits `plan.item_cancelled` and `plan.cancelled`) and wire `POST /plans/{planId}/cancel` and `/items/{itemId}/cancel`
- [x] T065 [P] [US6] Tests `services/api/tests/planner/test_edit_cancel.py` (stale etag, non-editable states, cancel running item produces settle and refund entries only through 001, unstarted cancel produces no ledger entry, refunded total equals ledger)
- [x] T066 [P] [US6] Server Actions `lib/actions/planner/{patch-plan,cancel-plan,cancel-item}.ts` and components `components/planner/cancel-dialog.tsx` plus edit affordances on `item-card.tsx` ("Rencana sudah berubah, muat ulang" on stale)

---

## Phase 9: User Story 7 - Custom local moments and settings (Priority: P3)

**Goal**: Tenant custom moments screened by G1, regional moments by province, time zones.

**Independent Test**: Quickstart Scenario 5 with a non-demo tester tenant.

- [x] T067 [US7] Custom moments in `services/api/app/planner/settings.py` (max 10, name 1 to 40 with G1 `CUSTOM_MOMENT_BLOCKED`, date or range up to 14 days within 12 months, in-use protection, demo refused) and wire `GET|POST /custom-moments`, `PUT|DELETE /custom-moments/{customMomentId}`; resolver includes them as `local_event`
- [x] T068 [P] [US7] Server Actions `lib/actions/planner/{list-custom-moments,save-custom-moment,delete-custom-moment}.ts` and page `app/(seller)/app/planner/moments/page.tsx`
- [x] T069 [P] [US7] Tests `services/api/tests/planner/test_custom_moments.py` (limits, G1 block, in-use delete refused, time zone windows)

---

## Phase 10: Cross-tenant, demo and polish

**Purpose**: Mandatory tenancy suite, demo seed, e2e, docs, cross-cutting checks.

- [x] T070 Cross-tenant negative suite `services/api/tests/tenancy/test_planner_cross_tenant.py` (tenant A vs B for calendar coverage, settings, custom moments, list, get, patch, delete, estimate, precheck, confirm, cancel, start now, cancel item, retry, series check, reminders, revision link, and dispatcher admission context) (FR-049)
- [x] T071 [P] Demo seed `services/api/scripts/seed_demo_plan.py` (idempotent draft "Promo 11.11 dan 12.12" with 2 items for `t-umkm-busari`) hooked into the 001 demo seeding step; demo limit tests in `services/api/tests/planner/test_demo_limits.py`
- [x] T072 [P] Playwright `e2e/planner.spec.ts` (merge to `main` and manual only: demo login, calendar, create 1-item plan for a moment at least 2 months ahead, estimate, confirm scheduled, cancel; 0 image runs) (run on dev pending, needs-azure issue)
- [x] T073 [P] Docs: planner flow in `docs/architecture/overall-flow.md`, `.agent/docs/{architecture,backend,folder-structure}.md`, config keys in `docs/deployment/00-conventions.md` if new app settings are added (`PLANNER_GLOBAL_MAX_INFLIGHT`, `PLANNER_TICK_S`)
- [x] T074 [P] Accessibility and anti-slop review of planner components (contrast, touch targets 44 px, 360 px one-handed, no shadows, blur, gradients, sparkle or emoji icons) with fixes
- [x] T075 Run quickstart PR checks and the em dash check (`scripts/check-no-em-dash.sh`); update `.agent/memory/` daily log and index

---

## Dependencies & Execution Order

### Phase Dependencies

- Setup (Phase 1) has no dependencies; Foundational (Phase 2) depends on Setup and blocks all stories.
- US1 (Phase 3) first (MVP entry point). US2 depends on US1's resolver (T029). US3 depends on US2 (confirmed plans) and T017 to T020.
- US4 depends on US2 (series look fields) and US3 (results) for the series check; T053 can start after US2.
- US5 depends on US3 (finished items); T060 reminders need only US1 and T020.
- US6 depends on US2 and US3 (cancel of started items).
- US7 depends on US1.
- Phase 10: T070 before any merge that exposes planner paths; others after the stories they cover.

### Parallel Opportunities

- T005 to T008 in parallel; T009 to T013, T015, T019 to T022, T026, T027 in parallel.
- Within stories, tasks marked [P] (tests, Server Actions, components) run in parallel with service work once the service contract is fixed.
- After US3, US4, US5, US6 and US7 can be staffed in parallel.

### Parallel Example: User Story 2

```text
T041 service tests  |  T042 Server Actions  |  T043 components
then T044 page (needs T042, T043)
```

## Implementation Strategy

### MVP First

1. Phases 1 and 2, then US1, US2, US3 (calendar, plan with estimate, background generation).
2. T070 tenancy suite before merge.
3. Add US6 (edit and cancel), US5 (review and reminders), US4 (series check), then US7.

### Notes

- Every task keeps tenant identity from `TenantContext`; no task accepts tenant ids or plan linkage from requests.
- No mock mode; fixtures only feed resolver, dispatcher and metric tests and the 001 recording double.
- Plan items are ordinary campaign runs: no task changes the 006 workflow, 007 gates, 009 Composer or 010 approval state machine.

---

## Phase 11: Converge (appended by /speckit.converge)

**Purpose**: Gaps found by comparing the spec, checklists and code after Phase 10.

- [x] T076 Period limited to 3 months from the current month (FR-008) in `services/api/app/planner/service.py` and `lib/planner/format.ts`
- [x] T077 Late moments (past latest start, date ahead) plannable with start mode `now` (edge case) in `service.py` and `core.window_for`
- [x] T078 Dispatcher drops no-longer-eligible style references and falls back from removed presets before admission with `STYLE_REF_DROPPED` / `PRESET_FALLBACK` notices (US4-5) in `dispatcher.py`
- [x] T079 `waiting_credits` sends a `plan_item_attention` notice once (FR-024, FR-040); engine unavailable at dispatch marks `IMAGE_ENGINE_UNAVAILABLE` instead of stalling the plan
- [x] T080 `plan.item_cancelled` audit per started item on plan cancel (FR-045, FR-053)
- [x] T081 Edited scheduled items are re-priced; a higher maximum sends them back to `draft` for confirmation (FR-043)
- [x] T082 Reminder tenants include every active seller tenant (FR-040); notifications carry `dateStatus` for "perkiraan" (FR-004)
- [x] T083 Custom moment window and lead days in `planner.yaml` (`schedule.customWindowDaysBefore`, `customLeadDays`)
- [x] T084 Span hygiene (no null run attribute), fix hint on attention, dispatch order ties by item position, bounded system queries, revision link TTL in `CampaignKind`
- [x] T085 Calendar drift applied to drafts at confirm; `MOMENT_REMOVED` blocks confirmation (FR-006)
- [x] T086 Tests: period limit, late moment, cancel audits, waiting-credits notice, cross-tenant reminders
- [x] T087 [P] Web: active plan editing (edit, remove, add items, rename, confirm added items), editable series look (preset, store photos, references, engine, fallback), fuller item brief sheet (goal, promo type and dates, facts, regulated toggles, languages), disabled confirm for blocked items, fix actions on item cards, attempt history, post-cancel polling for refunds, "perkiraan" on notifications

