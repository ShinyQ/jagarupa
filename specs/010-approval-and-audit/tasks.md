# Tasks: Human Approval and Audit Trail

**Input**: Design documents from `/specs/010-approval-and-audit/`

**Prerequisites**: plan.md, spec.md, research.md, data-model.md, contracts/, quickstart.md; features 001 to 009 merged (tenancy, roles, settings, audit writer, error envelope, i18n, demo policy and identity; `dev` Cosmos containers `approvals` and `audit`; library and `assets-idx`; engine provenance and raw generations; campaign result, hooks, preferences and Studio; Guardian verdicts; rules findings and confirmation service; composed assets, lineage and export gate).

**Tests**: Mandatory per constitution XIII and II: contract tests (workflow state machine equality and exhaustive transition table, all 010 schemas and examples, merged 006 result and brief schemas, audit entry patch coverage, OpenAPI snapshot, no schema combinators, i18n parity, audit immutability lint, RFC 8785 hash vectors) and the cross-tenant negative suite. Other tests are minimal and chosen for risk: separation of duties, BLOCKER never clearable, seal-then-commit recovery, chain tamper detection, and one live approval per tier on `dev` reusing at most 1 image run. No mock mode.

**Organization**: Tasks are grouped by user story so each story can be implemented and demonstrated independently.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies on incomplete tasks)
- **[Story]**: US1 to US8 from spec.md

## Path Conventions

Web app at repo root (`app/`, `components/`, `lib/`, `messages/`), api in `services/api/`, shared contracts in `contracts/`, e2e in `e2e/`.

---

## Phase 1: Setup (Shared Infrastructure)

**Purpose**: Frozen contracts, configuration skeletons, error codes, message keys and the one new dependency.

- [ ] T001 [P] Copy `approval-workflow.v1`, `approval-request.v1`, `approval-review.v1`, `approval-submit.request.v1`, `approval-decision.request.v1`, `approval-clearance.request.v1`, `approval-comment.request.v1`, `notification.v1`, `revision-reasons.v1` schemas, `approval-state-machine.v1.json` and approval examples to `contracts/approval/` from `specs/010-approval-and-audit/contracts/`
- [ ] T002 [P] Copy `asset-audit-record.v1`, `audit-export.v1`, `audit-record-summary.v1`, `audit-chain-verify.v1` schemas and audit examples to `contracts/audit/`, and create `contracts/audit/audit-entry.v1.schema.json` from the 001 data model plus `audit-entry.v1.patch.json`
- [ ] T003 [P] Apply `campaign-result.v1.patch.json` (widened `approval` enum, `approvalId`) and `campaign-brief.v1.patch.json` (`revisionOf`) to `contracts/campaign/campaign-result.v1.schema.json` and `contracts/campaign/campaign-brief.v1.schema.json`
- [ ] T004 [P] Merge `openapi.approval.yaml` into `contracts/openapi/api.snapshot.json` (16 operations) and add the `approval.requireMarketingSignoff` field to the 001 tenant settings schema in the snapshot
- [ ] T005 [P] Add 010 error codes (`APPROVAL_INVALID_TRANSITION`, `APPROVAL_CONFLICT`, `APPROVAL_SELF_REVIEW_FORBIDDEN`, `APPROVAL_OPEN_ITEMS`, `APPROVAL_NO_ELIGIBLE_ASSETS`, `APPROVAL_STALE`, `APPROVAL_COMMENT_REQUIRED`, `APPROVAL_NOT_APPLICABLE`, `APPROVAL_REVISION_INVALID`, `DEMO_PERSONA_NOT_AVAILABLE`) to `services/api/app/core/errors.py` and `errors.*` in `messages/{id,en}.json`
- [ ] T006 [P] Add `rfc8785` to `services/api/pyproject.toml` (uv lock)
- [ ] T007 [P] Create `services/api/config/approval_workflow.yaml` (equal to `approval-state-machine.v1.json`), `services/api/config/revision_reasons.yaml` (from `examples/revision-reasons.v1.json`) and `services/api/config/audit.yaml` (retention 5 and 10 years, purge disabled, verify max age 24 h, overdue 2 working days Asia/Jakarta)
- [ ] T008 [P] Add message skeletons `approval.*` (states, actions, open items, excluded reasons, SoD notice), `audit.*` (viewer, sections, chain status, export, PDF labels), `notifications.*`, `revision.chips.*`, `settings.approval.*`, `demo.persona.*` (Bahasa and English) in `messages/{id,en}.json`

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Chained audit service, workflow engine, request storage, eligibility, sealing and hook registration shared by every story.

**CRITICAL**: No user story work can begin until this phase is complete.

- [ ] T009 [P] Contract test `services/api/tests/contract/test_approval_contracts.py`: YAML equals `contracts/approval/approval-state-machine.v1.json`; all 010 schemas and examples validate; merged 006 result and brief schemas keep 006 to 009 examples valid; `revision_reasons.yaml` validates and `maps006` ids exist in 006 `reason_chips.yaml`; label keys present in both message files; flat lint (no `anyOf`, `oneOf`, `allOf`) on all 010 schemas
- [ ] T010 [P] Contract test `services/api/tests/contract/test_audit_contracts.py`: audit entry schema requires chain fields; every audit action string used under `services/api/app/` is listed in the patch; RFC 8785 canonical form and sha256 of `contracts/audit/examples/asset-audit-record.bnp-ig-feed.json` match a committed vector; immutability lint fails on `upsert_item`, `replace_item`, `patch_item` or `delete_item` against the audit container outside `audit/repository.py` chain-head replace
- [ ] T011 Implement `services/api/app/audit/canonical.py` (RFC 8785 canonical bytes, entry hash excluding `hash` and Cosmos system fields) and `services/api/app/audit/retention.py` (`retain_until(tier, created_at)` from `audit.yaml`)
- [ ] T012 Implement `services/api/app/audit/repository.py` (create-only audit docs, point reads, ordered scans by `seq` with continuation, chain-head read and etag replace, `max_seq` query) using the 001 Cosmos handle
- [ ] T013 Implement `services/api/app/audit/service.py` `AuditService.append(ctx, action, target, before, after, doc_type="audit_entry", body=None)` with per-tenant `asyncio.Lock`, head read, `seq`, `prevHash`, `hash`, `retainUntil`, `chainVersion`, create then head replace with etag, head repair from `max_seq` on first use and on conflict (research R8)
- [ ] T014 Make the 001 writer `services/api/app/tenancy/audit.py` delegate to `AuditService.append` so every existing feature's entries are chained without call-site changes
- [ ] T015 [P] Implement `services/api/scripts/audit_genesis.py` (idempotent per tenant: order unchained entries by `(createdAt, id)`, append `chain.genesis {count, digest}` as seq 1, stamp nothing on old entries) and wire it into the postprovision step list after seeding
- [ ] T016 [P] Unit test `services/api/tests/audit/test_chain.py` on an in-memory repository: 200 appends give gap-free seq and valid links; altered, deleted, inserted and reordered entries are each detected at the right position by `verify.py`; head repair after a simulated crash between create and head replace
- [ ] T017 Implement `services/api/app/audit/verify.py` (full and incremental verification from genesis or latest checkpoint, first break and kind, head `verified*` update) used by US3 and US6
- [ ] T018 Implement `services/api/app/approval/workflow.py` (load and validate `approval_workflow.yaml` against the frozen schema at startup, `transition(state, action, tier, roles, policy)`, `allowed_actions(request, person)`, SoD flag, comment rules, gates) with no tier branch outside the data
- [ ] T019 [P] Exhaustive table test `services/api/tests/approval/test_workflow_table.py`: every `(state, action, tier, role)` combination accepted exactly when listed; terminal states have no outgoing action; `approve` resolves to `awaiting_signoff` only with `requireMarketingSignoff`
- [ ] T020 [P] Implement `services/api/app/approval/models.py` (ApprovalRequest, Decision, Comment, OpenItem, EligibleAsset, ExcludedAsset matching `approval-request.v1`) and `services/api/app/approval/repository.py` (`approval_request` docs in `jr/approvals`, idempotent create per `resultId`, etag replace, tenant-prefix queries)
- [ ] T021 Implement `services/api/app/approval/eligibility.py`: read 009 `composed_asset` docs, latest 007 final verdict per asset, 008 run rules (open MAJOR, confirmations); compute eligible and excluded assets, open items (major_unconfirmed, pending_countersign, safety_review) and hash currency (research R4)
- [ ] T022 Implement `services/api/app/audit/record_builder.py`: build `asset-audit-record.v1` from the 006 run doc and FR-058 run audit, 005 generation provenance, 003 library assets (hash, category, consent at use, tombstone flag), 007 verdicts, 008 snapshot and confirmations, 009 composed asset and lineage, usage ledger cost, request decisions and comments; validate against the schema before returning
- [ ] T023 Implement seal-then-commit in `services/api/app/approval/service.py` (`_seal_and_commit(ctx, request, round)`: per-request lock, build records, append each as `asset.audit_sealed` via `AuditService`, then etag replace to `approved` with `sealedRecords`; idempotent `recover(ctx, request)` completing a transition when records for `(requestId, round)` exist) and unit test `services/api/tests/approval/test_seal_recovery.py`
- [ ] T024 Implement `services/api/app/approval/approved_assets.py`: mirror state into 006 `campaign_result.approval` and `approvalId`; on approval mark 009 `composed_asset.approved`, `approvalId`, `approvedAt`; enqueue `library.add_approved` with persisted `libraryIndexing` and 3 retries (research R15)
- [ ] T025 Implement `services/api/app/library/approved.py` (003 additive `add_approved(ctx, composedAssetId, candidateId)` creating kind `approved_campaign` entries through the existing verbalization and embedding pipeline at 0 credits with ledger usage) and make 003 library write models reject or ignore any `approved` field
- [ ] T026 Implement `SaveApprovalHookImpl` in `services/api/app/approval/hook_impl.py` (create `pending_approval` request idempotently, `not_applicable` for replays and results without composed assets, audit `approval.created`) and register it at api startup via the 006 hook registry
- [ ] T027 [P] Implement `services/api/app/approval/telemetry.py` and `services/api/app/audit/telemetry.py` (`jr.approval.*`, `jr.audit.*` spans with `jagarupa.*` attributes, lead-time metric; no person ids, comments or reasons)
- [ ] T028 [P] Add a no-tier-branch lint for `services/api/app/approval/` and `services/api/app/audit/` to `services/api/tests/contract/test_no_tier_branch.py`
- [ ] T029 [P] Generate `lib/types/approval.ts` and `lib/types/audit.ts` from the contracts

**Checkpoint**: Contract tests green; every audit entry of every feature is chained; a finished campaign run creates a `pending_approval` request.

---

## Phase 3: User Story 1 - UMKM seller approves or revises her result on the phone (Priority: P1) MVP

**Goal**: Owner approves in at most 2 taps or revises with chips back to the Studio; approval unlocks export and seals audit records.

**Independent Test**: quickstart section 2.

- [ ] T030 [US1] Implement `GET /api/v1/runs/{runId}/approval` and `GET /api/v1/approvals/{approvalId}` in `services/api/app/api/v1/approvals.py` (view with eligibility, open items, allowed actions, history; runs `recover`)
- [ ] T031 [US1] Implement `seller_approve` and `seller_revise` in `services/api/app/approval/service.py` (gates, safety acknowledgement, round freeze, seal-then-commit, notifications stub) and `POST /api/v1/approvals/{approvalId}/decisions` in `services/api/app/api/v1/approvals.py`
- [ ] T032 [US1] Implement `confirm` clearance (UMKM owner, 008 `final`) in `services/api/app/approval/clearances.py` and `POST /api/v1/approvals/{approvalId}/clearances`
- [ ] T033 [US1] Implement `services/api/app/approval/revision.py` (chips validation, forward mapped chips to 006 `preferences.apply_chips(source="revision")`, prefill) and `GET /api/v1/approvals/{approvalId}/revision-prefill`; add `revisionOf` validation to `services/api/app/campaign/admission.py` and supersede on seller approve of a revision
- [ ] T034 [P] [US1] Server Actions `lib/actions/approval/{get-run-approval,decide,clear,get-revision-prefill}.ts` via `internalFetch`
- [ ] T035 [P] [US1] Seller UI `components/approval/{approval-panel,open-item-list,clearance-dialog,revise-sheet,excluded-assets,state-badge}.tsx` (mobile-first, 2-tap approve, plain Bahasa summary, advice label for unverified rules, safety acknowledgement checkbox)
- [ ] T036 [US1] Mount the approval panel in `app/(seller)/app/studio/runs/[id]/page.tsx` and the revision prefill in `app/(seller)/app/studio/page.tsx` (`?revisionOf=`); hide actions for replays (`not_applicable`)
- [ ] T037 [US1] Extend the 009 `ExportGate` in `services/api/app/composer/export.py` to also require `composed_asset.approved == true` per asset (excluded assets of an approved request stay locked, `EXPORT_LOCKED`), and re-fetch the listing pack view after approval in `components/listing-pack/export-bar.tsx`
- [ ] T038 [P] [US1] Tests `services/api/tests/approval/test_umkm_flow.py`: approve with open MAJOR refused then allowed after confirm; BLOCKER asset excluded; stale hash refused; revise requires a chip; replay has no request; approved marks, result mirror and sealed records exist

**Checkpoint**: A seller can approve and export, or revise into a new linked run.

---

## Phase 4: User Story 2 - Bank asset goes from Marketing submit to Compliance decision (Priority: P1)

**Goal**: Submit, rule-by-rule review, approve, send back, reject, resubmit, with separation of duties.

**Independent Test**: quickstart section 3 steps 1, 2, 4 (approve) and 5.

- [ ] T039 [US2] Implement `submit` and `resubmit` in `services/api/app/approval/service.py` (Marketing only, freeze assets and hashes per round, snapshot sign-off setting, supersede the revised request) and `POST /api/v1/runs/{runId}/approval/submit`
- [ ] T040 [US2] Implement `approve`, `send_back`, `reject`, `withdraw` for enterprise in `services/api/app/approval/service.py` with separation of duties (submitters and run starter), comment rules, `approval.self_review_refused` audit, and `APPROVAL_CONFLICT` on stale etag or round
- [ ] T041 [US2] Implement `services/api/app/approval/review.py` (aggregate 007 final and in-loop verdicts, gates with `delegated` and `satisfied` for `REG-AUD-01` and `REG-HITL-01`, 008 findings and confirmations, versions with `newerAvailable`, excluded assets) and `GET /api/v1/approvals/{approvalId}/review`
- [ ] T042 [US2] Implement comments (`POST /api/v1/approvals/{approvalId}/comments`) with targets request, asset and finding in `services/api/app/approval/service.py`
- [ ] T043 [P] [US2] Server Actions `lib/actions/approval/{submit,get-review,comment}.ts`
- [ ] T044 [P] [US2] Console UI `components/approval/{review-report,decision-bar,request-history,comment-thread,sod-notice}.tsx` (asset tabs, verdict summary, gate list, finding table reusing the 007 evidence overlay, hidden controls under SoD)
- [ ] T045 [US2] Page `app/(console)/console/approvals/[id]/page.tsx` and a "Ajukan ke Compliance" action in the 006 console run result (`app/(console)/console/studio/runs/[id]/page.tsx`); console Studio revision prefill in `app/(console)/console/studio/page.tsx`
- [ ] T046 [P] [US2] Tests `services/api/tests/approval/test_enterprise_flow.py`: submit to approve; send back and resubmit round 2; reject terminal; SoD refusal for submitter and run starter including a member holding both roles; concurrent approve and send back gives one `APPROVAL_CONFLICT`

**Checkpoint**: Bank requests reach `approved` or `rejected` only through a different Compliance member.

---

## Phase 5: User Story 3 - Audit viewer and export (Priority: P1)

**Goal**: Compliance, Admin and UMKM owner view sealed records and export JSON and PDF.

**Independent Test**: quickstart section 5 steps 1 and 2.

- [ ] T047 [US3] Implement `GET /api/v1/audit/records` and `GET /api/v1/audit/records/{recordId}` in `services/api/app/api/v1/audit.py` (roles compliance, admin, owner; summary projection; filters; paging)
- [ ] T048 [US3] Implement `services/api/app/audit/export.py` (`audit-export.v1` with records, request history and chain verification using incremental mode when a full run is under 24 h old) and `GET /api/v1/approvals/{approvalId}/audit-export` writing `audit.exported`
- [ ] T049 [P] [US3] Server Actions `lib/actions/audit/{list-records,get-record,export-audit}.ts`
- [ ] T050 [P] [US3] `lib/audit/pdf.ts` rendering `audit-export.v1` to PDF with `jspdf-autotable` (sections, hashes, chain status, i18n labels, "berkas sudah dihapus" markers)
- [ ] T051 [P] [US3] UI `components/audit/{record-list,record-detail,chain-status-badge,export-buttons}.tsx` on `data-table-shell` and `pagination-bar`
- [ ] T052 [US3] Pages `app/(console)/console/audit/page.tsx`, `app/(console)/console/audit/[recordId]/page.tsx` and `app/(seller)/app/account/audit/page.tsx`; decision history (no export) for Marketing and Designer on the request view
- [ ] T053 [P] [US3] Test `services/api/tests/audit/test_export.py`: export validates against `audit-export.v1`; Marketing export refused with `ROLE_FORBIDDEN`; record fields cover every FR-040 section; deleted library asset shown as deleted

**Checkpoint**: Every approved asset has a viewable, exportable record.

---

## Phase 6: User Story 4 - Waivers and countersigns; BLOCKER never (Priority: P2)

**Goal**: Compliance clears MAJOR items with recorded reasons during review.

**Independent Test**: quickstart section 3 step 4.

- [ ] T054 [US4] Extend `services/api/app/approval/clearances.py` with `waive` (008 confirmation by Compliance, `countersigned`) and `countersign` (existing pending confirmation), SoD check, `approval.cleared` audit, and pass-through of 008 errors (`RULE_NOT_OVERRIDABLE`, `CONFIRMATION_REASON_INVALID`, `FINDING_NOT_OPEN`, `COUNTERSIGN_NOT_PENDING`)
- [ ] T055 [P] [US4] Extend `components/approval/clearance-dialog.tsx` for waive and countersign in the console (reason catalog from the 008 rule, "lainnya" text 10 to 300 characters, "Dikecualikan oleh Compliance" status)
- [ ] T056 [P] [US4] Test `services/api/tests/approval/test_clearances.py`: waive and countersign clear open items; BLOCKER and MINOR refused and nothing stored; SoD refusal for the submitter holding Compliance; waiver appears in the sealed record `clearances`

**Checkpoint**: Approval becomes possible only after every MAJOR item is cleared with a reason.

---

## Phase 7: User Story 5 - Approval queue and in-app notifications (Priority: P2)

**Goal**: Compliance works from a queue; everyone sees notifications within 10 seconds.

**Independent Test**: quickstart section 6.

- [ ] T057 [US5] Implement `services/api/app/approval/queue.py` (tenant-prefix query, filters, oldest-first sort, working-day overdue in Asia/Jakarta, counts, `canReview` per item) and `GET /api/v1/approvals`
- [ ] T058 [US5] Implement `services/api/app/approval/notifications.py` (create per FR-033 after each decision, best effort with one retry, 90-day listing, mark read) and `services/api/app/api/v1/notifications.py`; call it from submit, resubmit, decisions, hook (UMKM ready) and the no-reviewer check
- [ ] T059 [P] [US5] Server Actions `lib/actions/approval/list-approvals.ts` and `lib/actions/notifications/{get-summary,list,mark-read}.ts`
- [ ] T060 [P] [US5] UI `components/approval/queue-table.tsx` with stat-card counts and `components/layout/notification-bell.tsx` (5 s polling while visible, list of 50, mark one or all), mounted in both shells
- [ ] T061 [US5] Page `app/(console)/console/approvals/page.tsx` and navigation entries in `lib/nav/` (console sidebar "Persetujuan" and "Jejak Audit"; seller account "Riwayat audit")
- [ ] T062 [P] [US5] Script `services/api/scripts/seed_approvals.py` (requests in varied states for a tenant, no model calls) and test `services/api/tests/approval/test_queue_notifications.py` (order, filters, overdue, recipients, no comment text in notifications)

**Checkpoint**: Reviewers find work without leaving the app.

---

## Phase 8: User Story 6 - Tamper evidence and retention (Priority: P2)

**Goal**: Chain verification on demand and on export; retention stamped; purge is dry run in `dev`.

**Independent Test**: quickstart section 5 steps 3 and 4.

- [ ] T063 [US6] Implement `GET /api/v1/audit/chain/verify` in `services/api/app/api/v1/audit.py` (full or incremental, `audit.verified` entry) and the viewer banner for a broken chain in `components/audit/chain-status-badge.tsx`
- [ ] T064 [P] [US6] Implement `services/api/scripts/audit_purge.py` (operator Entra login, default `--dry-run`, removes only `retainUntil < now` in seq order when `purge.enabled`, appends `chain.checkpoint`) and make `verify.py` start from the latest checkpoint
- [ ] T065 [P] [US6] Implement `services/api/scripts/audit_tamper_drill.py` (disposable test tenant: seed entries through the service, alter and delete directly, run verification, clean up)
- [ ] T066 [P] [US6] Test `services/api/tests/audit/test_retention_purge.py`: `retainUntil` per tier; dry run writes nothing; enabled purge on the in-memory repository leaves a checkpoint from which verification is intact

**Checkpoint**: Tampering is visible on every view and export.

---

## Phase 9: User Story 8 - Demo personas for the bank approval (Priority: P2)

**Goal**: Judges show submit as Rina and approve as Sari with separation of duties intact.

**Independent Test**: quickstart section 3 with demo login.

- [ ] T067 [US8] Seed demo users `u-demo-rina` (marketing) and `u-demo-sari` (compliance) in `t-bank-nusantara-prima` in `services/api/scripts/seed_demo.py`; make the demo session start as Rina when entering the bank demo tenant (001 active-tenant flow)
- [ ] T068 [US8] Implement `POST /api/v1/me/demo-persona` in `services/api/app/api/v1/demo_persona.py` (demo and bank demo tenant only, `demo.persona_switched` audit) and `lib/actions/auth/demo-persona.ts` reissuing the session like the tenant switch
- [ ] T069 [P] [US8] `components/layout/demo-persona-switch.tsx` in the account menu (bank demo tenant only)
- [ ] T070 [US8] Extend the allowlist in `lib/demo/demo.config.ts` (persona switch, submit, decisions, clearances, comments, notifications read) and keep settings refused; test `services/api/tests/tenancy/test_demo_approval.py` (allowed actions pass, sign-off setting refused, persona switch refused outside the bank demo tenant)

**Checkpoint**: The judge storyline "Sari approves, audit export" runs on demo login.

---

## Phase 10: User Story 7 - Marketing final sign-off (Priority: P3)

**Goal**: Optional sign-off step after Compliance approval.

**Independent Test**: quickstart section 4.

- [ ] T071 [US7] Add `approval.requireMarketingSignoff` to 001 tenant settings (enterprise only, Admin only, audited) in `services/api/app/tenancy/` settings model and endpoint; snapshot at submit
- [ ] T072 [US7] Implement `sign_off` and sign-off `send_back` in `services/api/app/approval/service.py` (seal-then-commit on sign-off; notifications to Marketing on `awaiting_signoff`)
- [ ] T073 [P] [US7] Settings toggle in `app/(console)/console/settings/page.tsx` and sign-off controls in `components/approval/decision-bar.tsx`
- [ ] T074 [P] [US7] Test `services/api/tests/approval/test_signoff.py`: approve goes to `awaiting_signoff`, export stays locked, sign off by the submitter allowed, send back starts a new Compliance round, requests submitted before a setting change keep their policy

**Checkpoint**: Tenants can require the extra sign-off without code changes.

---

## Phase 11: Polish and Cross-Cutting Concerns

- [ ] T075 Cross-tenant suite `services/api/tests/tenancy/test_approval_cross_tenant.py`: tenant A cannot get, list, submit, decide, clear, comment, prefill, export, verify, list records or read notifications of tenant B; responses identical to missing ids; queue and viewer never list tenant B items
- [ ] T076 [P] Contract assertion for 011 in `services/api/tests/contract/test_approval_contracts.py`: when `contracts/mcp/save_asset.json` exists it has no approved field, and the 003 library write models drop `approved`
- [ ] T077 Live test `services/api/tests/live/test_approval_live.py` on `dev` (one image run reused): UMKM approve with export unlocked and records sealed; bank submit and Compliance approve with personas; export validates; chain intact
- [ ] T078 Extend `e2e/studio.spec.ts`: after the single image run, approve as the owner, assert listing pack unlock, open the audit viewer and export JSON (merge to `main` and manual only)
- [ ] T079 [P] Update `.agent/docs/{architecture,backend,authentication}.md` (approval and audit slices, chain, demo personas) and reference the approval state machine from `docs/architecture/overall-flow.md`
- [ ] T080 [P] i18n parity and em dash check over `messages/*.json`, `specs/010-approval-and-audit/` and new UI files
- [ ] T081 Run quickstart sections 1 to 7 on `dev` and record results in `.agent/memory/` per repository convention
- [ ] T082 [P] Timed usability checks on `dev`: seller approve path (SC-001, mid-range Android on 4G, 2 taps, under 10 s) and a 3-reviewer hallway test of the review page on a 3-asset request (SC-002, under 10 minutes average); record results in `specs/010-approval-and-audit/checklists/` notes
- [ ] T083 [P] Redaction test `services/api/tests/approval/test_redaction.py`: comments, reasons and notes never appear in audit entry `before`/`after`, span attributes, log records or notifications (FR-034, FR-056)

---

## Dependencies and Execution Order

- Setup (Phase 1): no dependencies.
- Foundational (Phase 2): depends on Setup; blocks all user stories. T013 depends on T011 and T012; T014 on T013; T023 on T013, T021 and T022; T026 on T020.
- US1 (Phase 3): depends on Phase 2.
- US2 (Phase 4): depends on Phase 2; reuses the view and decision endpoint from US1 (T030, T031).
- US3 (Phase 5): depends on Phase 2 (records are sealed by T023); UI needs an approved request from US1 or US2.
- US4 (Phase 6): depends on US2 (review context) and T032.
- US5 (Phase 7): depends on US2 for enterprise triggers; UMKM notification needs US1.
- US6 (Phase 8): depends on T017 and US3 viewer.
- US8 (Phase 9): depends on US2; needed before the demo.
- US7 (Phase 10): depends on US2.
- Polish (Phase 11): after the desired stories; T075 can start after US2.

### Parallel Opportunities

- T001 to T008 in parallel.
- T009, T010, T015, T016, T019, T020, T027, T028, T029 in parallel once their inputs exist.
- Web tasks (T034, T035, T043, T044, T049 to T051, T059, T060) in parallel with their api tasks.

### Parallel Example: User Story 2

```text
Task: "Server Actions lib/actions/approval/{submit,get-review,comment}.ts"
Task: "Console UI components/approval/{review-report,decision-bar,request-history,comment-thread,sod-notice}.tsx"
Task: "Tests services/api/tests/approval/test_enterprise_flow.py"
```

## Implementation Strategy

### MVP First (User Stories 1 to 3)

1. Phases 1 and 2 (contracts, chained audit service, workflow engine, sealing, hook).
2. US1 (seller approve unlocks export), US2 (bank submit and Compliance decision), US3 (audit viewer and export).
3. Validate quickstart sections 1, 2, 3 and 5; demo.

### Incremental Delivery

1. Add US4 (waivers) and US8 (demo personas) before the judge demo.
2. Add US5 (queue and notifications) and US6 (verification UI, purge).
3. Add US7 (sign-off) last; it is the first cut if late.
