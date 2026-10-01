# Tasks: Human Approval and Audit Trail

**Input**: Design documents from `/specs/010-approval-and-audit/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md; features 001 to 009 merged (tenancy, owner role, audit writer, error envelope, i18n, demo policy and identity; `dev` Cosmos containers `approvals` and `audit`; library and `assets-idx`; engine provenance and raw generations; campaign result, hooks, preferences and Studio; Guardian verdicts; rules findings and confirmation service; composed assets, lineage and export gate).

**Tests**: Mandatory per constitution XIII and II: contract tests (workflow state machine equality and exhaustive transition table, all 010 schemas and examples, merged 006 result and brief schemas, audit entry patch coverage, OpenAPI snapshot, no schema combinators, i18n parity, audit immutability lint, RFC 8785 hash vectors) and the cross-tenant negative suite. Other tests are minimal and chosen for risk: BLOCKER never clearable, seal-then-commit recovery, chain tamper detection, operator access audited, and one live approval on `dev` reusing at most 1 image run. No mock mode.

**Organization**: Tasks are grouped by user story so each story can be implemented and demonstrated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1, US3 and US6 from spec.md (US2, US4, US5, US7 and US8 removed by the 2026-09-30 descope)

## Path Conventions

Web app at repo root (`app/`, `components/`, `lib/`, `messages/`), api in `services/api/`, shared contracts in `contracts/`, e2e in `e2e/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Frozen contracts, configuration skeletons, error codes, message keys and the one new dependency.

- [x] T001 [P] Copy `approval-workflow.v1`, `approval-request.v1`, `approval-decision.request.v1`, `approval-clearance.request.v1`, `notification.v1`, `revision-reasons.v1` schemas, `approval-state-machine.v1.json` and approval examples to `contracts/approval/` from `specs/010-approval-and-audit/contracts/`
- [x] T002 [P] Copy `asset-audit-record.v1`, `audit-export.v1`, `audit-record-summary.v1`, `audit-chain-verify.v1` schemas and audit examples to `contracts/audit/`, and create `contracts/audit/audit-entry.v1.schema.json` from the 001 data model plus `audit-entry.v1.patch.json`
- [x] T003 [P] Apply `campaign-result.v1.patch.json` (widened `approval` enum, `approvalId`) and `campaign-brief.v1.patch.json` (`revisionOf`) to `contracts/campaign/campaign-result.v1.schema.json` and `contracts/campaign/campaign-brief.v1.schema.json`
- [x] T004 [P] Merge `openapi.approval.yaml` into `contracts/openapi/api.snapshot.json` (15 operations: 11 tenant, 4 operator)
- [x] T005 [P] Add 010 error codes (`APPROVAL_INVALID_TRANSITION`, `APPROVAL_CONFLICT`, `APPROVAL_OPEN_ITEMS`, `APPROVAL_NO_ELIGIBLE_ASSETS`, `APPROVAL_STALE`, `APPROVAL_COMMENT_REQUIRED`, `APPROVAL_NOT_APPLICABLE`, `APPROVAL_REVISION_INVALID`) to `services/api/app/core/errors.py` and `errors.*` in `messages/{id,en}.json`
- [x] T006 [P] Add `rfc8785` to `services/api/pyproject.toml` (uv lock)
- [x] T007 [P] Create `services/api/config/approval_workflow.yaml` (equal to `approval-state-machine.v1.json`), `services/api/config/revision_reasons.yaml` (from `examples/revision-reasons.v1.json`) and `services/api/config/audit.yaml` (retention 5 years, purge disabled, verify max age 24 h)
- [x] T008 [P] Add message skeletons `approval.*` (states, actions, open items, excluded reasons), `audit.*` (viewer, sections, chain status, export, PDF labels), `ops.audit.*`, `notifications.*`, `revision.chips.*` (Bahasa and English) in `messages/{id,en}.json`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Chained audit service, workflow engine, request storage, eligibility, sealing and hook registration shared by every story.

**CRITICAL**: No user story work can begin until this phase is complete.

- [x] T009 [P] Contract test `services/api/tests/contract/test_approval_contracts.py`: YAML equals `contracts/approval/approval-state-machine.v1.json`; all 010 schemas and examples validate; merged 006 result and brief schemas keep 006 to 009 examples valid; `revision_reasons.yaml` validates and `maps006` ids exist in 006 `reason_chips.yaml`; label keys present in both message files; flat lint (no `anyOf`, `oneOf`, `allOf`) on all 010 schemas
- [x] T010 [P] Contract test `services/api/tests/contract/test_audit_contracts.py`: audit entry schema requires chain fields; every audit action string used under `services/api/app/` is listed in the patch; RFC 8785 canonical form and sha256 of `contracts/audit/examples/asset-audit-record.bnp-ig-feed.json` match a committed vector; immutability lint fails on `upsert_item`, `replace_item`, `patch_item` or `delete_item` against the audit container outside `audit/repository.py` chain-head replace
- [x] T011 Implement `services/api/app/audit/canonical.py` (RFC 8785 canonical bytes, entry hash excluding `hash` and Cosmos system fields) and `services/api/app/audit/retention.py` (`retain_until(created_at)` from `audit.yaml`)
- [x] T012 Implement `services/api/app/audit/repository.py` (create-only audit docs, point reads, ordered scans by `seq` with continuation, chain-head read and etag replace, `max_seq` query) using the 001 Cosmos handle
- [x] T013 Implement `services/api/app/audit/service.py` `AuditService.append(ctx, action, target, before, after, doc_type="audit_entry", body=None)` with per-tenant `asyncio.Lock`, head read, `seq`, `prevHash`, `hash`, `retainUntil`, `chainVersion`, create then head replace with etag, head repair from `max_seq` on first use and on conflict (research R8)
- [x] T014 Make the 001 writer `services/api/app/tenancy/audit.py` delegate to `AuditService.append` so every existing feature's entries are chained without call-site changes
- [x] T015 [P] Implement `services/api/scripts/audit_genesis.py` (idempotent per tenant: order unchained entries by `(createdAt, id)`, append `chain.genesis {count, digest}` as seq 1, stamp nothing on old entries) and wire it into the postprovision step list after seeding
- [x] T016 [P] Unit test `services/api/tests/audit/test_chain.py` on an in-memory repository: 200 appends give gap-free seq and valid links; altered, deleted, inserted and reordered entries are each detected at the right position by `verify.py`; head repair after a simulated crash between create and head replace
- [x] T017 Implement `services/api/app/audit/verify.py` (full and incremental verification from genesis or latest checkpoint, first break and kind, head `verified*` update) used by US3 and US6
- [x] T018 Implement `services/api/app/approval/workflow.py` (load and validate `approval_workflow.yaml` against the frozen schema at startup, `transition(state, action, role)`, `allowed_actions(request, person)`, comment rules, gates)
- [x] T019 [P] Exhaustive table test `services/api/tests/approval/test_workflow_table.py`: every `(state, action, role)` combination accepted exactly when listed; terminal states have no outgoing action
- [x] T020 [P] Implement `services/api/app/approval/models.py` (ApprovalRequest, Decision, OpenItem, EligibleAsset, ExcludedAsset matching `approval-request.v1`) and `services/api/app/approval/repository.py` (`approval_request` docs in `jr/approvals`, idempotent create per `resultId`, etag replace, tenant-prefix queries)
- [x] T021 Implement `services/api/app/approval/eligibility.py`: read 009 `composed_asset` docs, latest 007 final verdict per asset, 008 run rules (open MAJOR, confirmations); compute eligible and excluded assets, open items (major_unconfirmed, safety_review) and hash currency (research R4)
- [x] T022 Implement `services/api/app/audit/record_builder.py`: build `asset-audit-record.v1` from the 006 run doc and FR-058 run audit, 005 generation provenance, 003 library assets (hash, category, consent at use, tombstone flag), 007 verdicts, 008 snapshot and confirmations, 009 composed asset and lineage, usage ledger cost, request decisions; validate against the schema before returning
- [x] T023 Implement seal-then-commit in `services/api/app/approval/service.py` (`_seal_and_commit(ctx, request, round)`: per-request lock, build records, append each as `asset.audit_sealed` via `AuditService`, then etag replace to `approved` with `sealedRecords`; idempotent `recover(ctx, request)` completing a transition when records for `(requestId, round)` exist) and unit test `services/api/tests/approval/test_seal_recovery.py`
- [x] T024 Implement `services/api/app/approval/approved_assets.py`: mirror state into 006 `campaign_result.approval` and `approvalId`; on approval mark 009 `composed_asset.approved`, `approvalId`, `approvedAt`; enqueue `library.add_approved` with persisted `libraryIndexing` and 3 retries (research R15)
- [x] T025 Implement `services/api/app/library/approved.py` (003 additive `add_approved(ctx, composedAssetId, candidateId)` creating kind `approved_campaign` entries through the existing verbalization and embedding pipeline at 0 credits with ledger usage) and make 003 library write models reject or ignore any `approved` field
- [x] T026 Implement `SaveApprovalHookImpl` in `services/api/app/approval/hook_impl.py` (create `pending_approval` request idempotently, `not_applicable` for replays and results without composed assets, audit `approval.created`) and register it at api startup via the 006 hook registry
- [x] T027 [P] Implement `services/api/app/approval/telemetry.py` and `services/api/app/audit/telemetry.py` (`jr.approval.*`, `jr.audit.*` spans with `jagarupa.*` attributes, lead-time metric; no person ids, notes or reasons)
Removed by descope (2026-09-30): T028 (no tier concept remains).

- [x] T029 [P] Generate `lib/types/approval.ts` and `lib/types/audit.ts` from the contracts

**Checkpoint**: Contract tests green; every audit entry of every feature is chained; a finished campaign run creates a `pending_approval` request.

---

## Phase 3: User Story 1 - UMKM seller approves by downloading or sharing, or revises, on the phone (Priority: P1) MVP

**Goal**: The owner's explicit download, ZIP or share action (at most 2 taps) is her approval, recorded as `approve_by_export` with its method and sealing the audit records before files are delivered; or she revises with chips back to the Studio (user, 2026-09-30: no separate approve step). T031, T035, T037 and T038 delivered the former "Setujui" step and are reworked by T084 to T086.

**Independent Test**: quickstart section 2.

- [x] T030 [US1] Implement `GET /api/v1/runs/{runId}/approval` and `GET /api/v1/approvals/{approvalId}` in `services/api/app/api/v1/approvals.py` (view with eligibility, open items, allowed actions, history; runs `recover`)
- [x] T031 [US1] Implement `seller_approve` and `seller_revise` in `services/api/app/approval/service.py` (gates, safety acknowledgement, round freeze, seal-then-commit, supersede the revised request per FR-022) and `POST /api/v1/approvals/{approvalId}/decisions` in `services/api/app/api/v1/approvals.py`
- [x] T032 [US1] Implement `confirm` clearance (UMKM owner, 008 `final`) in `services/api/app/approval/clearances.py` and `POST /api/v1/approvals/{approvalId}/clearances`
- [x] T033 [US1] Implement `services/api/app/approval/revision.py` (chips validation, forward mapped chips to 006 `preferences.apply_chips(source="revision")`, prefill) and `GET /api/v1/approvals/{approvalId}/revision-prefill`; add `revisionOf` validation to `services/api/app/campaign/admission.py` and supersede on seller approve of a revision
- [x] T034 [P] [US1] Server Actions `lib/actions/approval/{get-run-approval,decide,clear,get-revision-prefill}.ts` via `internalFetch`
- [x] T035 [P] [US1] Seller UI `components/approval/{approval-panel,open-item-list,clearance-dialog,revise-sheet,excluded-assets,state-badge}.tsx` (mobile-first, 2-tap approve, plain Bahasa summary, advice label for unverified rules, safety acknowledgement checkbox)
- [x] T036 [US1] Mount the approval panel in `app/(seller)/app/studio/runs/[id]/page.tsx` and the revision prefill in `app/(seller)/app/studio/page.tsx` (`?revisionOf=`); hide actions for replays (`not_applicable`)
- [x] T037 [US1] Extend the 009 `ExportGate` in `services/api/app/composer/export.py` to also require `composed_asset.approved == true` per asset (excluded assets of an approved request stay locked, `EXPORT_LOCKED`), and re-fetch the listing pack view after approval in `components/listing-pack/export-bar.tsx`
- [x] T038 [P] [US1] Tests `services/api/tests/approval/test_umkm_flow.py`: approve with open MAJOR refused then allowed after confirm; BLOCKER asset excluded; stale hash refused; revise requires a chip; replay has no request; approved marks, result mirror and sealed records exist

- [x] T087 [US1] Rework the decision for approval on export: rename `seller_approve` to `approve_by_export` in `services/api/config/approval_workflow.yaml` (workflowVersion 2, `trigger: export_action`, `methods`, policy step `seller_export_approval`, equal to the frozen JSON), `services/api/app/approval/service.py` and `services/api/app/approval/schemas.py` (required `method` `download`, `zip` or `share`; `composedAssetIds` must be eligible; `APPROVAL_METHOD_REQUIRED`; decision `method` and `exportTargets`; audit action `approval.approved_by_export`; FR-057), copy the updated 010 contracts into `contracts/approval/` and `contracts/audit/`, and regenerate `contracts/openapi/api.snapshot.json` and `lib/api-client/generated/schema.d.ts`
- [x] T088 [US1] Seller UI for approval on export: remove the "Setujui" button from `components/approval/approval-panel.tsx`, show the note "Mengunduh atau membagikan berarti kamu menyetujui materi ini" and keep "Revisi"; reuse `clearance-dialog` and the safety acknowledgement in the 009 export action sheet (`components/listing-pack/export-bar.tsx`, with 009 T071); update `lib/actions/approval/` and `lib/types/approval.ts`; update `approval.*` keys in `messages/{id,en}.json` (depends on T084)
- [x] T089 [P] [US1] Tests for approval on export in `services/api/tests/approval/test_workflow_table.py`, `test_umkm_flow.py` and `services/api/tests/tenancy/test_demo_approval.py`: `approve_by_export` without `method` refused; open MAJOR refused then allowed after confirm; BLOCKER asset never delivered; stale hash refused with nothing recorded; a repeat download of an approved request adds no decision; decision, audit entry and sealed records carry the method; demo session can approve by export (depends on T084)

**Checkpoint**: A seller approves by downloading, zipping or sharing, or revises into a new linked run.

---

## Phase 4: User Story 2 (removed)

Removed by descope (2026-09-30): T039, T040, T041, T042, T043, T044, T045, T046 (bank submit, Compliance review, separation of duties, rule-by-rule report, comments, console review UI).

---

## Phase 5: User Story 3 - Audit viewer and export (Priority: P1)

**Goal**: The owner views sealed records and exports JSON and PDF; platform operators do the same read-only from the 013 operator area.

**Independent Test**: quickstart section 5 steps 1 and 2, and section 4.

- [x] T047 [US3] Implement `GET /api/v1/audit/records` and `GET /api/v1/audit/records/{recordId}` in `services/api/app/api/v1/audit.py` (owner; summary projection; filters; paging)
- [x] T048 [US3] Implement `services/api/app/audit/export.py` (`audit-export.v1` with records, request history and chain verification using incremental mode when a full run is under 24 h old) and `GET /api/v1/approvals/{approvalId}/audit-export` writing `audit.exported`
- [x] T049 [P] [US3] Server Actions `lib/actions/audit/{list-records,get-record,export-audit}.ts`
- [x] T050 [P] [US3] `lib/audit/pdf.ts` rendering `audit-export.v1` to PDF with `jspdf-autotable` (sections, hashes, chain status, i18n labels, "berkas sudah dihapus" markers)
- [x] T051 [P] [US3] UI `components/audit/{record-list,record-detail,chain-status-badge,export-buttons}.tsx` on `data-table-shell` and `pagination-bar`
- [x] T052 [US3] Pages `app/(seller)/app/account/audit/page.tsx` and `app/(seller)/app/account/audit/[recordId]/page.tsx` (mobile-first, usable on desktop) with the decision history on the record view
- [x] T053 [P] [US3] Test `services/api/tests/audit/test_export.py`: export validates against `audit-export.v1`; record fields cover every FR-040 section; deleted library asset shown as deleted; `audit.exported` written
- [x] T084 [US3] Operator audit api `services/api/app/api/v1/ops_audit.py` (`/api/v1/ops/audit/{tenantId}/records`, `/records/{recordId}`, `/approvals/{approvalId}/audit-export`, `/chain/verify`; require `X-JR-Platform-Ops` and the 013 `PLATFORM_OPS_ALLOWLIST`, read-only, append `audit.ops_accessed` to the tenant chain)
- [x] T085 [P] [US3] Operator page `app/(ops)/ops/audit/page.tsx` and record page `app/(ops)/ops/audit/[tenantId]/[recordId]/page.tsx` in the 013 operator area with Server Actions in `lib/actions/audit/ops-audit.actions.ts` (list, get, export, verify chain; tenant picked from the 013 operator tenant list; reuses `components/audit/*`) (delivered by 013 in #74, closes #70)
- [x] T086 [P] [US3] Test `services/api/tests/audit/test_ops_audit.py`: operator calls work read-only and write `audit.ops_accessed`; tenant and demo sessions get `ROLE_FORBIDDEN`; unknown tenant ids return `NOT_FOUND`

**Checkpoint**: Every approved asset has a viewable, exportable record.

---

## Phase 6: User Story 4 (removed)

Removed by descope (2026-09-30): T054, T055, T056 (Compliance waivers and countersigns).

---

## Phase 7: Owner notifications (supports US1)

**Goal**: The owner sees "Promo siap dicek" within 10 seconds when a result is ready. The approval queue (former US5) was removed by the 2026-09-30 descope.

**Independent Test**: quickstart section 6.

- [x] T058 [US1] Implement `services/api/app/approval/notifications.py` (create `ready_for_approval` for the owner from the hook, best effort with one retry, 90-day listing, mark read) and `services/api/app/api/v1/notifications.py`
- [x] T059 [P] [US1] Server Actions `lib/actions/notifications/{get-summary,list,mark-read}.ts`
- [x] T060 [P] [US1] UI `components/layout/notification-bell.tsx` (5 s polling while visible, list of 50, mark one or all), mounted in the seller shell
- [x] T061 [US1] Navigation entry in `lib/nav/` (seller account "Riwayat audit")
- [x] T062 [P] [US1] Test `services/api/tests/approval/test_notifications.py` (owner recipient, 10-second visibility on the in-memory clock, no note or reason text in notifications)

Removed by descope (2026-09-30): T057 (approval queue).

**Checkpoint**: Reviewers find work without leaving the app.

---

## Phase 8: User Story 6 - Tamper evidence and retention (Priority: P2)

**Goal**: Chain verification on demand and on export; retention stamped; purge is dry run in `dev`.

**Independent Test**: quickstart section 5 steps 3 and 4.

- [x] T063 [US6] Implement `GET /api/v1/audit/chain/verify` in `services/api/app/api/v1/audit.py` (full or incremental, `audit.verified` entry) and the viewer banner for a broken chain in `components/audit/chain-status-badge.tsx`
- [x] T064 [P] [US6] Implement `services/api/scripts/audit_purge.py` (operator Entra login, default `--dry-run`, removes only `retainUntil < now` in seq order when `purge.enabled`, appends `chain.checkpoint`) and make `verify.py` start from the latest checkpoint
- [x] T065 [P] [US6] Implement `services/api/scripts/audit_tamper_drill.py` (disposable test tenant: seed entries through the service, alter and delete directly, run verification, clean up)
- [x] T066 [P] [US6] Test `services/api/tests/audit/test_retention_purge.py`: `retainUntil` is 5 years for every tenant; dry run writes nothing; enabled purge on the in-memory repository leaves a checkpoint from which verification is intact

**Checkpoint**: Tampering is visible on every view and export.

---

## Phase 9: Demo allowlist (supports US1 and US3)

**Goal**: Demo login on `t-umkm-busari` can approve by export (download, ZIP, share), revise, confirm and export audits; retention and purge stay refused. Bank demo personas (former US8) were removed by the 2026-09-30 descope.

- [x] T070 [US1] Extend the allowlist in `lib/demo/demo.config.ts` (decisions, clearances, notifications read) and keep retention and purge refused; test `services/api/tests/tenancy/test_demo_approval.py` (allowed actions pass, operator operations refused for demo sessions)

Removed by descope (2026-09-30): T067, T068, T069 (demo personas).

**Checkpoint**: The judge storyline "Sari approves, audit export" runs on demo login.

---

## Phase 10: User Story 7 (removed)

Removed by descope (2026-09-30): T071, T072, T073, T074 (Marketing final sign-off).

---

## Phase 11: Polish and Cross-Cutting Concerns

- [x] T075 Cross-tenant suite `services/api/tests/tenancy/test_approval_cross_tenant.py`: tenant A cannot get, list, decide, clear, prefill, export, verify, list records or read notifications of tenant B; responses identical to missing ids; the viewer never lists tenant B items; tenant sessions cannot call operator audit operations
- [x] T076 [P] Contract assertion for 011 in `services/api/tests/contract/test_approval_contracts.py`: when `contracts/mcp/save_asset.json` exists it has no approved field, and the 003 library write models drop `approved`
- [ ] T077 Live test `services/api/tests/live/test_approval_live.py` on `dev` (one image run reused): owner ZIP download on `t-umkm-busari` records `approve_by_export` method `zip` and seals the records before delivery; export validates; chain intact (implemented, skipped without `JR_LIVE_TESTS`; live run tracked in #69, needs-azure)
- [ ] T078 Extend `e2e/studio.spec.ts`: after the single image run, download the ZIP as the owner, assert the approval recorded with method `zip`, open the audit viewer and export JSON (merge to `main` and manual only) (implemented in `e2e/dev/studio.spec.ts`; live run tracked in #69, needs-azure)
- [x] T079 [P] Update `.agent/docs/{architecture,backend,authentication}.md` (approval and audit slices, chain, demo allowlist, operator audit access) and reference the approval state machine from `docs/architecture/overall-flow.md`
- [x] T080 [P] i18n parity and em dash check over `messages/*.json`, `specs/010-approval-and-audit/` and new UI files
- [ ] T081 Run quickstart sections 1, 2 and 4 to 7 on `dev` and record results in `.agent/memory/` per repository convention (tracked in #68, needs-azure)
- [ ] T082 [P] Timed usability check on `dev`: seller download or share path that approves (SC-001, mid-range Android on 4G, 2 taps, under 10 s) and the judge seller story (SC-011, under 3 minutes); record results in `specs/010-approval-and-audit/checklists/` notes (tracked in #68, needs-azure)
- [x] T083 [P] Redaction test `services/api/tests/approval/test_redaction.py`: reasons and notes never appear in audit entry `before`/`after`, span attributes, log records or notifications (FR-034, FR-056)

---

## Dependencies and Execution Order

- Setup (Phase 1): no dependencies.
- Foundational (Phase 2): depends on Setup; blocks all user stories. T013 depends on T011 and T012; T014 on T013; T023 on T013, T021 and T022; T026 on T020.
- US1 (Phase 3): depends on Phase 2.
- US3 (Phase 5): depends on Phase 2 (records are sealed by T023); UI needs an approved request from US1; operator tasks T084 to T086 need the 013 operator flag.
- Owner notifications (Phase 7): depend on T026.
- US6 (Phase 8): depends on T017 and US3 viewer.
- Demo allowlist (Phase 9): depends on US1; needed before the demo.
- Removed phases 4, 6 and 10 have no tasks.
- Polish (Phase 11): after the desired stories; T075 can start after US1.

### Parallel Opportunities

- T001 to T008 in parallel.
- T009, T010, T015, T016, T019, T020, T027, T029 in parallel once their inputs exist.
- Web tasks (T034, T035, T049 to T051, T059, T060, T085) in parallel with their api tasks.

### Parallel Example: User Story 3

```text
Task: "Server Actions lib/actions/audit/{list-records,get-record,export-audit}.ts"
Task: "lib/audit/pdf.ts rendering audit-export.v1 to PDF"
Task: "Test services/api/tests/audit/test_export.py"
```

## Implementation Strategy

### MVP First (User Stories 1 and 3)

1. Phases 1 and 2 (contracts, chained audit service, workflow engine, sealing, hook).
2. US1 (the seller's download, ZIP or share records her approval, owner notification, demo allowlist) and US3 (audit viewer and export, operator access).
3. Validate quickstart sections 1, 2, 4 and 5; demo.

### Incremental Delivery

1. Add US6 (verification UI, tamper drill, purge dry run).
