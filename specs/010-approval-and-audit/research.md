# Research: Human Approval and Audit Trail

Phase 0 decisions for `specs/010-approval-and-audit`. Every item resolves a Technical Context unknown or fixes an integration pattern with features 001 to 009.

## R1. Approval runs outside the workflow

- **Decision**: The 006 `SaveApprovalHook.save(ctx, result, audit)` implementation (`SaveApprovalHookImpl`) creates the approval request and ends; all decisions are separate api operations after the run ended. No Agent Framework `request_info` pause.
- **Rationale**: Doc 12 open question resolved toward "separate endpoint"; runs have a 10-minute deadline (006 FR-017) and a single api replica with an in-memory registry, so waiting hours for Compliance inside a workflow is impossible.
- **Alternatives**: `ctx.request_info` human-in-the-loop (blocks a workflow instance for days, lost on restart); approval inside the run event stream (events expire after 7 days).

## R2. Storage layout

- **Decision**: Cosmos `jr/approvals` (HPK `/tenantId,/id`, provisioned by 002): `approval_request` (id `ap-<ulid>`) and `notification` (id `n-<ulid>`). Cosmos `jr/audit` (001): chained `audit_entry` docs, new `asset_audit_record` docs (id `aar-<ulid>`) and one `audit_chain_head` doc per tenant (id `chain-head`). 006 `campaign_result` gains `approvalId` and a widened `approval` enum; 009 `composed_asset` gains `approved`, `approvalId`, `approvedAt`. Config files: `services/api/config/approval_workflow.yaml`, `revision_reasons.yaml`, `audit.yaml`.
- **Rationale**: Uses the containers the conventions reserve for `approvals` and `audit`; no infra change; tenant-first keys (constitution II).
- **Alternatives**: New `notifications` container (needs a 002 change for little value); approval fields on the run doc (mixes decision history with run data and grows the run doc).

## R3. Frozen state machine as data

- **Decision**: `approval_workflow.yaml` holds `states`, `terminal`, `actions` (id, from states, to state, allowed roles, tiers, requires comment, min/max length, separation of duties flag) and `policies` per tier (`umkm`: `[seller_decision]`; `enterprise`: `[submit, compliance_review, marketing_signoff?]`). The committed JSON form `contracts/approval/approval-state-machine.v1.json` is the frozen contract; a contract test asserts that the YAML equals it and that the engine's transition function accepts exactly the listed triples. The enterprise sign-off step is enabled by the tenant setting `approval.requireMarketingSignoff` (001 settings, additive), snapshotted at submit.
- **Rationale**: "Approval states and transitions frozen" in the description; constitution III tier differences as data; one engine for both tiers.
- **Alternatives**: Hard-coded enum transitions per tier (tier branches, not auditable as data).

## R4. Eligibility and open items

- **Decision**: `eligibility.compute(ctx, runId)` reads 009 `composed_asset` docs (status, content hash, channel), the latest final gate verdict per asset from the 007 repository, and the 008 run rules view (`open MAJOR` list and confirmations). Eligible = status `composed` and final verdict present and no BLOCKER finding in it. Open items = MAJOR findings of stage `copy` or `final` on eligible assets (plus run-level copy findings) whose fingerprint has no confirmation, confirmations `pending_countersign` (enterprise), and safety `worstSeverity == 2` on eligible assets without an acknowledgement in the current decision. The round freezes `[{composedAssetId, channelId, contentHash}]`; approve re-reads hashes and refuses with `APPROVAL_STALE` on any difference.
- **Rationale**: Reuses 007 and 008 as the only sources of findings and confirmations; hashes make "what was approved" exact.
- **Alternatives**: Copy findings into the request at submit (duplicates 008 state and drifts after countersigns).

## R5. Waivers and countersigns through 008

- **Decision**: `POST /api/v1/approvals/{approvalId}/clearances` with `kind: waive|countersign|confirm`. The 010 service checks role, state and separation of duties, then calls the 008 in-process `ConfirmationService.confirm(ctx, runId, fingerprint, reasonId, reasonText, actor)` (role `compliance` gives `countersigned`, role `owner` gives `final`) or `.countersign(ctx, confirmationId, actor)`. BLOCKER and MINOR are refused by 008 (`RULE_NOT_OVERRIDABLE`). A waiver is a 008 confirmation made by Compliance during review; 010 records the confirmation id in the decision history and the audit entry `approval.waived`.
- **Rationale**: One record type for MAJOR acceptance (008 already defines status and fields); 010 adds only the review context and separation of duties. Keeps the 008 standalone endpoints and their demo refusal unchanged while 010's endpoint is on the demo allowlist (spec FR-053).
- **Alternatives**: A separate `waiver` document (two sources of truth for MAJOR acceptance).

## R6. Separation of duties

- **Decision**: The request stores `runStartedBy` and `submitters[]` (every person who submitted or resubmitted). Actions flagged `sod: true` in the state machine (`approve`, `send_back`, `reject`, `waive`, `countersign`) are refused with `APPROVAL_SELF_REVIEW_FORBIDDEN` when the actor is in that set, checked server-side in the decision service before any write; each refusal writes `approval.self_review_refused`. The view returns `allowedActions` computed with the same function so the UI hides controls. Applies only when the policy has a review step (enterprise).
- **Rationale**: Enforcement point on the server (constitution I and II); person-based, not role-based, so multi-role members are covered.
- **Alternatives**: Role-based check only (misses a Marketing plus Compliance member reviewing their own work).

## R7. Revise flow and prefill

- **Decision**: UMKM `seller_revise` stores chips (from `revision_reasons.yaml`, localized keys) and an optional note, sets `changes_requested`, forwards mapped chips to the 006 `preferences.apply_chips(brandId, chips, source="revision")`, and returns `{prefillRef: approvalId}`. The Studio page loads `getRevisionPrefill(approvalId)` (Server Action) which returns the original `campaign-brief.v1` plus revision feedback; the brief gains optional `revisionOf` (`ap-...`), validated at admission (same tenant, request in `changes_requested`, or `in_review`/`pending_approval` for enterprise revisions). The saved result of a revision run creates its own request with `revisionOf`; submitting it (enterprise) or approving it (UMKM) withdraws the old request with reason `superseded`.
- **Rationale**: No new generation path; credits handled by 006 admission (FR-015); chips reuse the 006 bandit.
- **Alternatives**: Re-entering the old run (workflow instances are never reused, 006 FR-013).

## R8. Hash-chained shared audit service

- **Decision**: New slice `services/api/app/audit/` owns `AuditService.append(ctx, action, target, data) -> AuditEntry`, used by every feature (001 `audit_entry` writer delegates to it). Per tenant: an `asyncio.Lock` (single api replica) plus an optimistic update of the `chain-head` doc (etag). Steps: read head `{seq, hash}`, build entry with `seq = head.seq + 1`, `prevHash = head.hash`, `retainUntil`, compute `hash = sha256(canonical(entry without hash))`, `create_item` (id `a-<ulid>` or `aar-<ulid>`), then replace head with etag. Canonical form is RFC 8785 JSON Canonicalization Scheme via the small `rfc8785` package. Recovery: on the first append per tenant after start, and on head etag conflict, the service queries `MAX(seq)` for the tenant and repairs the head before writing. Genesis: `scripts/audit_genesis.py` (idempotent, run in postprovision or by the operator) orders pre-existing unchained entries by `(createdAt, id)` and appends `chain.genesis {count, digest}` where digest is the sha256 of their concatenated canonical forms; verification starts at genesis.
- **Rationale**: Tamper evidence for every entry (spec FR-046) without new infra; single replica per 00-conventions makes in-process serialization valid; the etag guard catches accidental second writers.
- **Alternatives**: Cosmos transactional batch (impossible: HPK `/tenantId,/id` gives every doc its own logical partition); Azure Confidential Ledger (new service, region and cost); per-record hash only (no deletion or reorder detection).

## R9. Asset audit record builder and sealing order

- **Decision**: `audit_record.build(ctx, request, asset)` copies values from: 006 run doc and FR-058 run audit (brief, structured brief, shot specs refs, models and deployments with effort, loops, cost), 005 generation records (engine requested and served, model version, fallback, raw generation ref and C2PA presence), 003 library assets used (id, role, category, content hash, consent at use from the 006 reference record), 007 verdicts (in-loop and final, scores, pass marks, gates, findings with evidence refs, calibration and Slop versions), 008 snapshot (pack ids and versions, fingerprint) and confirmations, 009 composed asset (content hash, IPTC written, lineage, catalog versions, safety result), usage ledger (credits, IDR, USD estimate), request decisions and comments count. Validated against `asset-audit-record.v1` before append. Sealing order inside the request lock: validate transition and eligibility, build all records, append each through `AuditService` (`asset.audit_sealed`), then replace the request with etag to `approved` carrying the record ids. If the process stops between append and request update, the reconciler (`approval.recover` on view and at startup) finds sealed records for `(requestId, round)` and completes the transition idempotently; records are never appended twice for the same `(requestId, round, composedAssetId)`.
- **Rationale**: "No approved state without records" (spec FR-037) with an idempotent completion instead of a distributed transaction.
- **Alternatives**: Commit approval first and seal asynchronously (window with approved but unrecorded assets, violating `REG-AUD-01`).

## R10. Audit export: JSON on the server, PDF in the browser

- **Decision**: `GET /api/v1/approvals/{approvalId}/audit-export` returns `audit-export.v1` JSON (request history, one `asset-audit-record.v1` per approved asset, chain verification result and head hash, generated time, generator version) and writes `audit.exported`. The Server Action returns it to the console, which offers "Ekspor JSON" (download of the exact JSON) and "Ekspor PDF" rendered in the browser with the existing `jspdf` and `jspdf-autotable` (`lib/export-utils.ts` pattern) using i18n labels, printing every hash. GET keeps demo sessions working without a new allowlist entry for the export itself.
- **Rationale**: No new server dependency; JSON is the evidence of record and is the same bytes that were hashed; PDF is a view.
- **Alternatives**: Server-side PDF with `reportlab` or headless Chromium (new dependency or heavy container change).

## R11. Chain verification cost

- **Decision**: `GET /api/v1/audit/chain/verify?mode=full|incremental`. Full: stream the tenant's entries ordered by `seq` (continuation tokens), recompute each hash and link, stop at the first break. Incremental: from the last verified position stored on the head (`verifiedSeq`, `verifiedHash`, `verifiedAt`) to the current head. Exports use incremental when a full verification ran within the last 24 hours, else full; the viewer offers "Periksa ulang penuh". Budget: about 10k entries in under 5 s on the single replica.
- **Rationale**: Keeps SC-007 export times while still covering every entry on a regular full pass.
- **Alternatives**: Full verification on every export (slow for large tenants); no verification on export (break unnoticed).

## R12. Notifications by polling

- **Decision**: `notification` docs in `approvals`, written by the decision service after the request update (best effort, retried once, never blocking the decision). The top bar bell (both shells) calls the Server Action `getNotificationSummary()` every 5 s while the tab is visible and on navigation; list shows the latest 50 (`ORDER BY createdAt DESC` within the tenant prefix, filtered by recipient). Mark read: `POST /api/v1/notifications/read {ids[] | all: true}`. Notifications older than 90 days are not listed.
- **Rationale**: In-app only (spec); no extra SSE endpoint or ingress cap handling; 5 s polling meets SC-008 at hackathon scale.
- **Alternatives**: SSE notification stream (another long-lived Route Handler with the 240 s cap), Web Push (out of scope).

## R13. Queue and viewer queries

- **Decision**: Queue: query `approval_request` within the tenant prefix filtered by state and optional fields, sorted in memory by `submittedAt` (at most a few hundred items per tenant at hackathon scale), paged 20. Audit viewer: query `asset_audit_record` within the tenant prefix with filters on stored summary fields (`sealedAt`, `brandId`, `channelId`, `approverIds`, `ruleIds`), projection of summary fields for the list, full document on open.
- **Rationale**: Default Cosmos indexing suffices; no composite index or 002 change.
- **Alternatives**: Composite indexes via Bicep (infra change for small data).

## R14. Demo personas

- **Decision**: Seed two demo users `u-demo-rina` (display "Rina (Demo)", membership `marketing` in `t-bank-nusantara-prima`) and `u-demo-sari` ("Sari (Demo)", `compliance`), provider `demo`. The 001 demo session keeps `u-demo` for `t-umkm-busari` (its bank membership stays only so the tenant switcher lists the bank); switching the demo session to the bank tenant reissues it as `u-demo-rina`; `POST /api/v1/me/demo-persona {persona: rina|sari}` validates `demo: true`, active tenant `t-bank-nusantara-prima`, returns the persona identity, the web reissues the cookie (same as the 001 active-tenant switch) and audits `demo.persona_switched`. Demo allowlist additions in `lib/demo/demo.config.ts`: `POST /api/v1/me/demo-persona`, `POST /api/v1/runs/{runId}/approval/submit`, `POST /api/v1/approvals/{approvalId}/decisions`, `POST /api/v1/approvals/{approvalId}/clearances`, `POST /api/v1/approvals/{approvalId}/comments`, `POST /api/v1/notifications/read`. Settings changes stay refused (existing 001 rule).
- **Rationale**: Separation of duties stays real in the demo; minimal additive change to 001.
- **Alternatives**: Demo exemption from separation of duties (hides a key control); pre-seeded requests from a fictional submitter (consumed by shared judges).

## R15. Approved assets into the library and index

- **Decision**: After the request commits `approved`, the service marks each approved `composed_asset` (`approved: true`, `approvalId`, `approvedAt`) and enqueues `library.add_approved(ctx, composedAssetId, pickedCandidateId)` (003 service, kind `approved_campaign`, reusing verbalization and embeddings, 0 credits, ledger usage recorded). The request keeps `libraryIndexing: pending|done|failed` with up to 3 retries (background task, persisted flag so a restart resumes). Only this path writes `approved` flags; the 003 library write API and the future 011 `save_asset` schema carry no approved field and the repository ignores it if present.
- **Rationale**: Synthesis G8 (approved assets to Blob and index), 006 style references from approved assets, synthesis L6 (`save_asset` never sets approved).
- **Alternatives**: Index inside the approval transaction (slow external calls in the decision path).

## R16. Retention and purge

- **Decision**: `config/audit.yaml`: `retentionYears: {umkm: 5, enterprise: 10}`, `purge: {enabled: false}`. `retainUntil = createdAt + years` stamped by `AuditService`. `scripts/audit_purge.py` (operator, Entra login, default `--dry-run`) lists entries with `retainUntil < now` per tenant; with `purge.enabled` it deletes them in `seq` order and appends `chain.checkpoint {fromSeq, toSeq, lastRemovedHash}`; verification starts from the latest checkpoint. The api has no delete path; the purge script is the only one and lives outside the api.
- **Rationale**: Spec FR-048 and FR-049; dry run in `dev` protects the demo.
- **Alternatives**: Cosmos TTL per item (silent deletion, breaks the chain without a checkpoint).

## R17. Immutability guard in code

- **Decision**: `app/audit/repository.py` exposes only `create_item`, point reads and queries on the `audit` container (plus `replace` on the `chain-head` doc type). A contract test scans `services/api/app/` for `upsert_item`, `replace_item`, `delete_item`, `patch_item` against the audit container client outside that head-doc function and fails the build. Pilot hardening (out of scope): a Cosmos custom data role with only create and read on `audit` for `id-jr-api`.
- **Rationale**: Spec FR-038 enforced by construction and CI.
- **Alternatives**: Convention only.

## R18. Overdue marker

- **Decision**: Working days Monday to Friday in `Asia/Jakarta`, computed in the api from `submittedAt` of the current round; overdue after 2 working days in `in_review`; no holiday calendar (spec assumption).

## R19. Pages and Server Actions

- **Decision**: Seller: approval panel inside the 006 result page `app/(seller)/app/studio/runs/[id]/page.tsx` plus `app/(seller)/app/account/audit/page.tsx` (owner audit list and export). Console: `app/(console)/console/approvals/page.tsx` (queue), `app/(console)/console/approvals/[id]/page.tsx` (review), `app/(console)/console/audit/page.tsx` and `app/(console)/console/audit/[recordId]/page.tsx`, settings toggle in the existing console settings page. Server Actions in `lib/actions/approval/` and `lib/actions/audit/`, `lib/actions/notifications/`; no new Route Handler.
- **Rationale**: Constitution I (Server Actions default); single-home rule.

## R20. Telemetry

- **Decision**: Spans `jr.approval.decide`, `jr.approval.clear`, `jr.approval.seal`, `jr.audit.append`, `jr.audit.verify`, `jr.audit.export` with `jagarupa.tenant`, `jagarupa.tier`, `jagarupa.run_id`, `jagarupa.approval.id`, `.state`, `.action`, `.round`, `.open_items`, `.waivers`, `.wait_ms`, `jagarupa.audit.seq`, `jagarupa.audit.chain_ok`; no person ids, comments or reasons. Metric `jagarupa.approval.lead_time_ms` (created to approved) for 013 dashboards.
- **Rationale**: Doc 16 attribute conventions; spec FR-054.

## R21. Error codes

- **Decision**: New: `APPROVAL_INVALID_TRANSITION` (409), `APPROVAL_CONFLICT` (409), `APPROVAL_SELF_REVIEW_FORBIDDEN` (403), `APPROVAL_OPEN_ITEMS` (409, details list), `APPROVAL_NO_ELIGIBLE_ASSETS` (409), `APPROVAL_STALE` (409), `APPROVAL_COMMENT_REQUIRED` (422), `APPROVAL_NOT_APPLICABLE` (409), `APPROVAL_REVISION_INVALID` (422), `ROLE_FORBIDDEN` (403), `AUDIT_RECORD_NOT_FOUND` (404), `DEMO_PERSONA_NOT_AVAILABLE` (403); reused `RULE_NOT_OVERRIDABLE`, `RULE_NOT_CONFIRMABLE` (008), `DEMO_FORBIDDEN` (001). All in the 001 error envelope with i18n keys.
