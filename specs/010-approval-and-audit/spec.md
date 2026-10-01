# Feature Specification: Human Approval and Audit Trail

**Feature Branch**: `010-approval-and-audit`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description (enterprise workflow parts removed by the 2026-09-30 descope): "Human approval and audit trail. UMKM: single seller confirm (approve / revise with reason chips back to Studio) on mobile. Notifications in-app, approval states and transitions frozen. Approval unlocks export/share (009) and marks asset approved (only human approval sets approved; MCP save_asset never does). Immutable append-only audit record per final asset: brief, library assets used, rules and pack versions checked, model and image engine versions, Guardian/Slop findings and scores, loops, confirmations, approver identities and timestamps, cost, C2PA/IPTC lineage, tenant; audit viewer and export (PDF/JSON) for the seller and platform operators; tamper-evidence (hash chain) and retention policy; cross-tenant tests. Out of scope: dashboards (013), MCP (011)."

## Overview

JagaRupa never publishes on its own: a person always decides (constitution V, guardrail layer G8). This feature is that decision point and the record that proves it. It implements the save and approval hook frozen by feature 006, turns the campaign result into an approval request, records the seller's approval when she explicitly downloads, ZIPs or shares the result in feature 009, and seals an immutable audit record for every approved asset.

There is one single-step workflow (no tier) and no separate approve step (user, 2026-09-30): the seller (tenant `owner`) reviews the previews on her phone, and her own explicit download, "Unduh semua" (ZIP) or "Bagikan ke WhatsApp" (share) action on the result counts as her approval; it is recorded exactly like an approval (approver, method, time, asset set) and seals the audit record before the files are delivered. "Revisi" (revise with reason chips, back to the Studio) stays available as an optional path. MAJOR findings need her recorded confirmation with a reason (008) before the action completes; BLOCKER findings can never be confirmed and exclude the asset. She is told in the app when a result is ready to check. The multi-step Marketing and Compliance workflow, separation of duties, Compliance waivers, Marketing final sign-off, the Compliance approval queue and the bank demo personas were removed by the 2026-09-30 descope.

Every audit entry of a tenant is appended to a hash chain so tampering is detectable, and approved assets get a self-contained audit record (brief, library assets, rules and pack versions, models and engine, Guardian and Slop scores and findings, loops, confirmations, approver and times, cost, provenance lineage, tenant) that the seller can view and export as JSON or PDF; platform operators (MII ops) can verify the chain and view and export records from the operator area.

Depends on: feature 001 (tenancy from the session, tenant role `owner`, audit entries in the `audit` container, error envelope, i18n, seller PWA shell, demo identity and demo policy in `internalFetch`), feature 002 (`dev` environment, Cosmos containers `approvals` and `audit` with hierarchical keys `/tenantId`, `/id`), feature 003 (library assets, tombstones, shared index `assets-idx` with a kind field), feature 005 (engine requested and served, raw generations with their C2PA manifest), feature 006 (campaign result with `approval` field, save and approval hook `SaveApprovalHook.save(ctx, result, audit)`, run audit data FR-058, reason chips and preset weights, Studio prefill, replays), feature 007 (Guardian report with in-loop and final verdicts, Slop scores, safety results, process gates reported `delegated`), feature 008 (rule findings, open MAJOR list, rule confirmations with status `final`, reason catalogs, pack ids and versions), feature 009 (composed assets with content hashes, lineage and IPTC markers, listing pack whose download, ZIP and share actions record the approval through this feature before delivering files), feature 013 (platform operations allowlist and operator area).

Sources of truth: `docs/research/business/03-personas-and-jtbd.md` (Bu Sari; human sign-off always mandatory; journey stages 8 and 9; the bank personas are out of scope), `docs/research/business/04-regulatory-and-brand-rules.md` (severity definitions only; bank rules out of scope), `docs/research/technical/16-eval-and-observability.md` (`jagarupa.*` attributes), `docs/research/technical/13-guardrails-and-safety.md` (G8 human approval, approved assets to Blob and the index, safety audit), `docs/research/technical/10-foundry-image-models.md` (C2PA manifest on raw output, IPTC on composed files, lineage in Cosmos), `docs/research/business/07-umkm-segment.md` (seller confirms, MAJOR needs a tap to confirm), `docs/research/technical/12-agent-framework-and-service.md` (approval as a separate endpoint, not a paused workflow), `docs/research/99-synthesis.md` (approval workflow and audit trail Must), constitution v2.0.1 (UMKM only; the seller's explicit download, ZIP or share action is the approval).

### Terms

- **Approval request**: the unit the seller decides on. One request per campaign result, covering every composed asset of that result that is eligible for approval. Identified `ap-<id>`.
- **Approval state**: one of the frozen states `pending_approval`, `changes_requested`, `approved`, `withdrawn`; results that can never be approved (replays, results without composed assets) show `not_applicable`.
- **Round**: the counter of seller decisions on a request (0 before the first decision); each decision freezes the eligible assets and content hashes it applied to.
- **Decision**: a recorded action on a request (approve by export, seller revise, withdraw, superseded) with person, role, time, round, approval method for approve by export, and reason chips or note.
- **Approve by export**: the decision recorded when the owner's explicit download, ZIP or share action is taken on a request that is not yet `approved`; it is the only way a request becomes `approved`. Its method is `download`, `zip` or `share`.
- **Eligible asset**: a composed asset of the result with status `composed`, a final gate verdict, and no open BLOCKER finding.
- **Open item**: something that must be resolved before a download, ZIP or share action can complete (and so before approval): an open MAJOR finding without a confirmation, or a safety result of severity 2 not yet acknowledged by the owner.
- **Asset audit record**: the immutable, self-contained record sealed for each approved asset at approval time.
- **Audit chain**: the per-tenant, append-only sequence of all audit entries (001 entries, 008 and 009 entries, decisions, asset audit records), where each entry carries the hash of the previous one.
- **Retention policy**: one fixed policy (5 years) that sets how long audit entries are kept (`retainUntil`).
- **Platform operator**: an MII ops staff identity on the 013 platform operations allowlist; not a tenant role.
- **Notification**: an in-app message to the owner about a result that is ready to check.

Removed by descope (2026-09-30): terms workflow policy (tiered), waiver, separation of duties, approval queue.

## Clarifications

### Session 2026-09-30

- Q: What is the unit of approval: each composed channel asset, or the whole campaign result? → A: One approval request per campaign result covering all of its eligible composed assets; decisions apply to the whole set; assets that are blocked or missing are listed as excluded and never approved; an asset audit record is still sealed per approved asset (confirmed by user 2026-09-30).
- Q: How does the optional Marketing final sign-off work? → A: Removed by descope (2026-09-30): there is no Marketing role or final sign-off, so this assumed decision is moot.
- Q: How can the single demo identity show the bank approval without breaking separation of duties? → A: Removed by descope (2026-09-30): there is no bank demo tenant, no demo personas and no separation of duties, so this assumed decision is moot.
- Q: How long are audit entries and asset audit records kept? → A: 5 years from the entry time for every tenant (updated by the 2026-09-30 descope: the enterprise 10-year tier is removed); no tenant role can delete or shorten them; deleting library assets or composed files never deletes audit entries; after expiry, entries are removed only by an operator purge job that runs as a dry run in `dev` and writes a chain checkpoint entry (assumed, pending user review).
- Q: How strong must tamper evidence be in this feature? → A: A per-tenant hash chain over every audit entry, verified on demand and on every export, with the chain position and head hash printed in every export; the service has no update or delete path for audit entries; anchoring checkpoints in write-once storage is pilot scope (assumed, pending user review).

### Session 2026-09-30 (user review)

- Q: Can composed assets be downloaded or shared before human approval? → A: There is no separate approve step. The seller's own explicit Download, ZIP or Share (to WhatsApp) action on a campaign result counts as her approval. It is recorded exactly like an approval in the audit trail (approver = owner, method `download`, `zip` or `share`, timestamp, asset set) and seals the audit record before the files are delivered; previews are always visible; blocked assets (open BLOCKER findings, or otherwise not eligible) can never be downloaded or shared; an open MAJOR finding still needs the recorded 008 confirmation and a Content Safety severity 2 (`needs_review`) result the owner's acknowledgement before the action completes. The former "Setujui" button is removed; "Revisi" stays as an optional path back to the Studio; one approval per campaign result is kept (user, 2026-09-30).

### Session 2026-09-30 (descope)

- Q: Is the enterprise multi-step approval (Marketing submit, Compliance review, send back, reject, Marketing final sign-off) kept? → A: No. Banking and enterprise are hard-removed; approval is seller confirm only (approve or revise; since the 2026-09-30 user review, approve is the seller's explicit download, ZIP or share action). User Stories 2, 4, 5 and 7 and their FRs are removed.
- Q: Are separation of duties, Compliance waivers and countersigns kept? → A: No. The single-seller tenant has only the `owner` role; MAJOR findings are cleared only by the owner's recorded 008 confirmation, BLOCKER never.
- Q: Are the bank demo personas (Rina Marketing, Sari Compliance) kept? → A: No. Demo login uses only `t-umkm-busari`; User Story 8 and FR-052 are removed.
- Q: Is retention tiered? → A: No. There is no tier; retention is 5 years (the former UMKM value) for every tenant.
- Q: Who can view and export audit records? → A: The tenant owner for her own tenant, and platform operators (013 allowlist) from the operator area, read-only and audited in the tenant's chain. The Compliance approval queue is removed.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - UMKM seller approves by downloading or sharing, or revises, on the phone (Priority: P1)

Bu Sari's keripik campaign finishes with two composed assets (Instagram feed and WhatsApp Status) that passed the final gate. The result screen shows the assets, a one-line summary of the checks in plain Bahasa ("Semua pemeriksaan lolos" or the list of items needing attention), the listing pack actions (download, "Unduh semua", "Bagikan ke WhatsApp") with the note "Mengunduh atau membagikan berarti kamu menyetujui materi ini", and "Revisi". There is no separate "Setujui" button. One MAJOR item remains (a nutrition claim), so when she taps "Bagikan ke WhatsApp" a sheet asks her to confirm it; she picks the reason "klaim sudah disetujui BPOM" and confirms. Her approval is recorded with method `share`, the audit records are sealed and the share sheet opens. On another run she taps "Revisi", picks the chips "warna norak" and "teks kurang pas", adds a short note, and lands in the Studio with the same brief prefilled and her feedback attached; the new run is linked to the old request.

**Why this priority**: The seller is the primary customer and her approval, given by her explicit export action, is what proves a person decided; without this feature the 009 listing pack stays locked. It is the single approve path that the synthesis marks Must.

**Independent Test**: On `dev`, as the owner of `t-umkm-busari`, finish one campaign run (1 image run), tap "Unduh semua" on a mobile browser and verify the request state `approved` with one decision `approve_by_export` method `zip`, the delivered ZIP, the sealed asset audit records, and that the approved assets appear in the library as approved campaign assets; then revise a second result (or the replay-free fixture result) and verify `changes_requested`, the Studio prefill and the link to the new run.

**Acceptance Scenarios**:

1. **Given** a campaign result with eligible assets and no open items, **When** the owner taps download, "Unduh semua" or "Bagikan ke WhatsApp", **Then** the request becomes `approved` with one decision `approve_by_export` carrying the method (`download`, `zip` or `share`), the owner, the time and the frozen asset set, one asset audit record per approved asset is sealed, and only then are the files delivered, all within at most 2 taps from the result screen.
2. **Given** an open MAJOR finding, **When** the owner taps download, ZIP or share, **Then** a sheet shows the rule in plain Bahasa, the evidence, the reason choices from the rule's catalog and the advice label when the rule is unverified; the action (and the approval) completes only after she confirms with a reason (confirmation `final`); if she cancels, nothing is recorded and nothing is delivered.
3. **Given** a result whose asset has an open BLOCKER finding, **When** the owner opens the result, **Then** that asset is shown as "tidak bisa diunduh atau dibagikan" with the rule and the fix and is never downloaded, zipped or shared; if no eligible asset remains, only "Revisi" is offered.
4. **Given** the owner taps "Revisi", **When** she picks at least one reason chip (optional note up to 200 characters) and continues, **Then** the request becomes `changes_requested`, the Studio opens prefilled from the same brief with the chips and note shown as revision feedback, the chips feed the 006 preset preferences, and a run started from there is linked as a revision of the request.
5. **Given** a request in `changes_requested`, **When** the owner returns to it and taps download, ZIP or share, **Then** it is approved by that action if its assets are unchanged and have no open items.
6. **Given** a safety result of severity 2 (`needs_review`) on an eligible asset, **When** the owner taps download, ZIP or share, **Then** she must first tick "Saya sudah memeriksa gambar ini" and the acknowledgement is recorded with the decision.
7. **Given** a replay run ("Putar ulang"), **When** its result is shown, **Then** approval shows `not_applicable`, download, ZIP, share and revise are not offered.
8. **Given** a result becomes ready for approval, **When** its request is created, **Then** the owner gets an in-app notification "Promo siap dicek" linking to the result within 10 seconds.
9. **Given** a BLOCKER finding, **When** anyone tries to confirm it or approve its asset through any path, **Then** it is refused with `RULE_NOT_OVERRIDABLE` and nothing is stored.
10. **Given** an `approved` request, **When** the owner downloads or shares again (any method), **Then** the files are delivered without a new decision; each export writes the 009 export audit entry only.

---

### User Story 3 - Every approved asset has an immutable audit record that the seller can view and export (Priority: P1)

After approval, Bu Sari opens "Jejak Audit" in the seller app, filters by date and channel, and opens the record of the Instagram feed asset. It shows, in one place: the brief and structured brief, the brand kit version, the library assets used (with their content hashes and consent status at use), rules packs and versions, rules fingerprint, channel catalog version, rubric and calibration versions, the models and deployments with reasoning effort, the image engine requested and served with its model version, the Guardian and Slop scores and all findings, loops used and loop cap, every confirmation with reason, every decision with person, role and time, the cost, the provenance lineage (raw generation with its C2PA manifest status, IPTC marker written, lineage reference and content hash of the composed file) and the tenant. She exports the request as JSON and as PDF to keep as proof for a marketplace or BPOM question. Both show the chain position and a "Rantai utuh" check. An MII operator can open the same records read-only from the operator area when supporting her.

**Why this priority**: Constitution X requires an audit record for every final asset; "yours and safe" needs proof of what was checked and who approved it.

**Independent Test**: After approving one run on `dev` in `t-umkm-busari` by downloading its ZIP, open the audit viewer, verify every field listed in FR-040 against the source records of 003 and 005 to 009, export JSON and PDF, validate the JSON against the frozen `asset-audit-record.v1` schema, recompute the record hashes, and verify the chain.

**Acceptance Scenarios**:

1. **Given** a request becomes `approved`, **When** approval completes, **Then** one asset audit record per approved asset is written within 10 seconds, appended to the tenant's audit chain, and never changes afterwards.
2. **Given** the owner, **When** she opens the audit viewer, **Then** she can list records by date range, brand, channel, state and rule id, open a record with every FR-040 field, and see the full decision history of its request.
3. **Given** a record, **When** "Ekspor JSON" is chosen, **Then** a JSON document valid against `asset-audit-record.v1` (one record per approved asset plus the request history) is produced within 5 seconds with each record's hash, sequence number and previous hash; **When** "Ekspor PDF" is chosen, **Then** a readable Bahasa (or English) PDF with the same content and hashes is produced within 10 seconds.
4. **Given** a library asset used by an approved asset was later deleted (003 tombstone), **When** the record is viewed, **Then** the reference and content hash are still shown with "berkas sudah dihapus".
5. **Given** a platform operator on the 013 allowlist, **When** they open a tenant's audit records from the operator area, **Then** they can view, verify and export read-only, and every access writes `audit.ops_accessed` to that tenant's chain; tenant sessions never see the operator area.
6. **Given** any export, **When** it is produced, **Then** an audit entry `audit.exported` is written with the request, format and actor.

---

### User Story 6 - Tampering with the audit trail is detectable and retention is enforced (Priority: P2)

An operator edits one stored audit entry directly in the database to test the controls. When Bu Sari opens the audit viewer, the chain check shows "Rantai rusak di entri #1284" with the first broken position, and any export states the break. Records carry a retention date 5 years ahead. No one in the tenant can delete an entry. The operator runs the purge job in dry-run mode; it lists what would be removed after retention and writes nothing in `dev`.

**Why this priority**: Constitution X and a defensible audit trail; without tamper evidence the record is only a log.

**Independent Test**: On `dev`, seed a test tenant with 200 audit entries through the normal service path, verify the chain, alter one entry and delete another directly in the store, verify both breaks are reported at the right positions, then run the purge dry run and confirm it writes nothing.

**Acceptance Scenarios**:

1. **Given** any audit entry written by any feature through the shared audit service, **When** it is stored, **Then** it carries the tenant's next sequence number, the previous entry's hash, its own hash over its canonical content, and `retainUntil` from the retention policy (5 years).
2. **Given** an intact chain, **When** verification runs, **Then** it reports "Rantai utuh" with the entry count and head hash; **Given** an altered, inserted, reordered or deleted entry, **Then** it reports the first broken position and the kind of break.
3. **Given** any request to update or delete an audit entry through the service, **When** it arrives, **Then** no such operation exists; the only write is append.
4. **Given** the tenant owner, **When** she looks for a way to delete or edit audit entries or change retention, **Then** there is none.
5. **Given** the purge job, **When** it runs in `dev`, **Then** it is a dry run that lists entries past `retainUntil` and writes nothing; when enabled for pilot it removes only expired entries and appends a checkpoint entry carrying the removed range and the last removed hash so later verification starts from the checkpoint.

---

### Removed by descope (2026-09-30)

- User Story 2 (bank Marketing submit to Compliance decision), User Story 4 (Compliance waivers), User Story 5 (Compliance approval queue; the owner notification moved to US1), User Story 7 (Marketing final sign-off) and User Story 8 (bank demo personas) removed.

---

### Edge Cases

- Assets change after the request opened (re-compose, post fix): the frozen content hashes no longer match; the download, ZIP or share action is refused with `APPROVAL_STALE` (nothing is recorded or delivered); the result screen reloads the current assets.
- The owner acts on the same request from two devices at once: the first decision wins; the second is refused with `APPROVAL_CONFLICT` and sees the new state.
- A rules pack gets a new version after the run: the approval view and the audit record use the versions snapshotted by the run; the approval view shows a notice "Ada versi aturan yang lebih baru" but no re-check is run in this feature.
- A run ended `partial` without composition, `failed`, or `cancelled`: no eligible asset; approval shows `not_applicable` with the reason.
- The final gate verdict of an asset is missing: the asset is excluded with reason "Pemeriksaan akhir belum lengkap".
- All assets are excluded (BLOCKER or missing verdict): download, ZIP and share are not offered; only revise.
- The approval is recorded but the file delivery then fails (network, link expiry): the request stays `approved` (her explicit action was the decision); she can retry the download or share without a new decision.
- The owner cancels the confirmation sheet or the device share sheet after the approval was recorded: the approval stands; cancelling the confirmation sheet before it is recorded records nothing.
- A decision arrives for a request of another tenant or a guessed id: not found (`NOT_FOUND`), identical to a missing id.
- Revision notes contain a phone number, URL or abusive text: notes are stored as tenant business data, shown only within the tenant, never sent to models, events, logs or telemetry; length limits apply.
- The approved-asset library entry fails to index: approval still succeeds and is not rolled back; the library entry retries and shows "sedang diproses".
- Audit write fails during approval: the approval is not committed and no file is delivered; the person sees an error and can retry; no approved state exists without its asset audit records.
- Chain verification finds a break: viewing and exporting still work; the break is printed on every export and shown as a warning banner; nothing is repaired automatically.
- A UMKM seller has more than 200 approved assets: the audit viewer paginates; exports are per request.
- A revision run from a revised request is itself revised: the chain of `revisionOf` links is kept and shown as "Revisi ke-2".

## Requirements *(mandatory)*

### Functional Requirements

**Approval requests and the frozen state machine**

- **FR-001**: The system MUST implement the 006 save and approval hook so that every campaign result with at least one composed asset creates exactly one approval request in state `pending_approval`, idempotent per result; replay results and results without composed assets MUST show `not_applicable` and never get a request.
- **FR-002**: The approval states MUST be exactly `pending_approval`, `changes_requested`, `approved`, `withdrawn`, with `not_applicable` as a display value only; `approved` and `withdrawn` MUST be terminal.
- **FR-003**: The allowed transitions, actions and the actor allowed to take them MUST be defined in one frozen, versioned state machine definition, checked by a contract test against the implementation: `pending_approval` or `changes_requested` to `approved` (owner, approve by export, taken only from her explicit 009 download, ZIP or share action, with method `download`, `zip` or `share`) or to `changes_requested` (owner, seller revise); `pending_approval` or `changes_requested` to `withdrawn` (owner, withdraw with an optional note of up to 200 characters; or system, superseded by a revision). Any other action MUST be refused with `APPROVAL_INVALID_TRANSITION`.
- **FR-004**: The workflow MUST be one fixed single-step policy (the tenant owner decides) defined only in the state machine data; there is no tier and no per-tenant workflow setting.
- **FR-005**: Each request MUST record: run, result, brand, run starter, current state, round number, eligible assets with content hashes frozen per round, excluded assets with reasons, `revisionOf` link, and an append-only list of decisions with person, role, time, round, action, approval method and export targets (approve by export), reason chips and note, acknowledgements and the confirmations touched.
- **FR-006**: The result `approval` field (006) MUST mirror the request state so the 009 export gate reads it; the value `approved` MUST be written only by this feature's decision service.
- **FR-007**: Decisions MUST use optimistic concurrency on the request: a decision based on a stale state or round MUST be refused with `APPROVAL_CONFLICT`.

**Eligibility and gating**

- **FR-008**: An asset MUST be eligible only when its 009 status is `composed`, it has a final gate verdict (007), and the latest final verdict has no BLOCKER finding; others MUST be listed as excluded with the reason and MUST never be approved or unlocked.
- **FR-009**: Approve by export MUST be refused with `APPROVAL_NO_ELIGIBLE_ASSETS` when no eligible asset exists, and with `APPROVAL_STALE` when the content hash of any eligible asset differs from the hash shown in the result view the action was based on; nothing is then recorded or delivered and the result view reloads the current assets.
- **FR-010**: Approve by export MUST be refused with `APPROVAL_OPEN_ITEMS` (listing them, so the web shows the confirmation sheet and retries the same action) while any open item exists: an open MAJOR finding (from copy checks, rules checks or the final gate of an eligible asset) without a confirmation, or a safety result of severity 2 on an eligible asset without an acknowledgement by the owner.
- **FR-011**: Approval MUST NOT depend on MINOR or INFO findings.

**Seller confirm**

- **FR-012**: On the seller surface, the result screen MUST show the eligible assets, a plain Bahasa summary of the checks, open items with the rule in plain words, evidence, reason choices and the advice label for unverified rules, the 009 download, ZIP and share actions with the note "Mengunduh atau membagikan berarti kamu menyetujui materi ini", and "Revisi"; there MUST be no separate approve button. The owner's explicit download, ZIP or share action on a request in `pending_approval` or `changes_requested` MUST record the approval (approve by export) before any file is delivered, and downloading or sharing without open items MUST take at most 2 taps from the result screen.
- **FR-013**: The owner MUST be able to confirm an open MAJOR finding from the result screen or the export confirmation sheet with a reason from the rule's catalog (or "lainnya" with 10 to 300 characters) through the 008 confirmation service, producing a `final` confirmation.
- **FR-014**: "Revisi" MUST require at least one reason chip from a localized revision reason catalog (data, not code) and accept an optional note of up to 200 characters; it MUST set the request to `changes_requested`, open the Studio prefilled from the same brief with the chips and note shown as revision feedback, forward chips that map to 006 reason chips to the 006 preference update, and link any run started from that prefill as a revision (`revisionOf`) of the request.
- **FR-015**: A new run started from a revision MUST be admitted and charged like any other run (006); revising MUST NOT spend credits by itself.
- **FR-022**: When the result of a revision run creates its approval request, the request it revises MUST become `withdrawn` with reason `superseded` in the same operation.
- **FR-057**: The approve-by-export decision MUST record approver (owner person id, display name, role), method (`download`, `zip` or `share`), time, round, the eligible asset set with frozen content hashes it applies to, the composed assets the action targeted, acknowledgements and the confirmations touched; it MUST be written to the tenant's audit chain (`approval.approved_by_export`) and copied into every sealed asset audit record.

**Confirmations**

- **FR-026**: BLOCKER findings MUST NOT be confirmable or excludable from gating by any role or path; attempts MUST be refused with `RULE_NOT_OVERRIDABLE` and store nothing.
- **FR-027**: Every confirmation used by a request MUST be listed in the request and in the asset audit records with rule id, pack id and version, severity, finding fingerprint, reason, person, role and time.

**Export gate and approved assets**

- **FR-030**: Files MUST be delivered by download, ZIP and share (009) only for assets marked approved by this feature (the eligible assets of a request in `approved`); for a request in `pending_approval` or `changes_requested` the owner's explicit download, ZIP or share action MUST first record the approval (approve by export) and deliver only after it is committed; excluded assets MUST never be delivered; `withdrawn` and `not_applicable` MUST keep the actions locked. Later downloads or shares of an `approved` request MUST NOT create new decisions.
- **FR-031**: On approval, each approved composed asset MUST be marked approved with the request id and time, and the approved asset and its picked base candidate MUST be added to the tenant library as approved campaign assets and to the shared index with the approved kind so they become style references and "find similar" results (006, 003); indexing failures MUST retry without undoing the approval.
- **FR-032**: No path other than the owner's explicit download, ZIP or share action recorded through this feature (approve by export) MUST set an asset or result to approved; the save operation used by the MCP server (011) and any other service MUST NOT accept or set an approved flag, and the stored approved flag MUST be ignored if supplied by any request.

**Notifications**

- **FR-033**: The system MUST create an in-app notification for the tenant owner when a result is ready for approval ("Promo siap dicek").
- **FR-034**: Notifications MUST be visible within 10 seconds, list the latest 50 per person with unread state, link to the result, support mark one and mark all as read, and contain only titles, states, counts and links, never notes, reasons or finding text; they MUST be scoped to the person and the active tenant.

**Asset audit record**

- **FR-037**: When a request becomes `approved`, the system MUST seal one asset audit record per approved asset in the same operation; the approval MUST NOT be committed if sealing fails.
- **FR-038**: Asset audit records MUST be immutable: no update or delete operation MUST exist in the service for them or for any other audit entry.
- **FR-039**: An asset audit record MUST be self-contained (copying values, not only referencing mutable documents) so it stays complete when runs, events (7-day expiry), library assets or files are later removed.
- **FR-040**: An asset audit record MUST contain: tenant id and tenant name; brand and brand kit version; request id, run id, result id, candidate id and round count; the brief and structured brief as submitted; library assets used with ids, roles, categories, content hashes and consent status at use; rules pack ids and versions, rules fingerprint, channel catalog and pack group versions, rubric id and version, Slop definition version and Guardian calibration version; models and deployments used with reasoning effort; image engine requested and served with model version and whether a fallback happened; generations and composite records by reference with hashes; in-loop and final Guardian verdicts with brand score, Slop score, pass marks, gates and all findings with rule ids, severities and evidence references; loops used and loop cap; every confirmation (FR-027); every decision with person id, display name, role and time; safety results and acknowledgements; cost in credits, IDR and estimated USD; provenance lineage (raw generation reference with C2PA manifest presence, IPTC `DigitalSourceType` written, lineage reference, composed file content hash, format, size, channel); chain sequence, previous hash, own hash and `retainUntil`.
- **FR-041**: Personal data in audit records MUST be limited to person id, display name and role; email addresses MUST NOT be stored in asset audit records or exports.

**Audit viewer and export**

- **FR-042**: The audit viewer MUST be available to the tenant owner for her own tenant, and read-only to platform operators on the 013 allowlist from the operator area (every operator access appends `audit.ops_accessed` to that tenant's chain); it MUST list asset audit records with filters (date range, brand, channel, state, rule id) and paging, and show a record with all FR-040 fields and the request history.
- **FR-044**: Export MUST be per request, in JSON (canonical, valid against the frozen `asset-audit-record.v1` export schema, including each record's hash, sequence and previous hash plus the chain verification result and head hash) within 5 seconds, and in PDF (same content, Bahasa or English per the viewer's language, hashes printed) within 10 seconds; the JSON export is the authoritative form.
- **FR-045**: Every export MUST write an audit entry `audit.exported` with request, format and actor.

**Tamper evidence and retention**

- **FR-046**: Every audit entry of a tenant, from every feature, MUST be written through one shared audit service that assigns a gap-free per-tenant sequence number, the previous entry's hash and the entry's own SHA-256 hash over its canonical content; existing entries written before this feature MUST be covered by a per-tenant genesis entry that records their count and a hash over them.
- **FR-047**: Chain verification MUST recompute hashes and links for a tenant and report intact (count, head hash) or the first broken position and kind (content changed, link broken, sequence gap, duplicate); it MUST run on demand from the audit viewer and on every export.
- **FR-048**: Retention MUST be one data value (5 years) stamped as `retainUntil` on every entry; no tenant role MUST be able to delete, edit or shorten retention; deleting library assets, composed files or runs MUST NOT delete audit entries.
- **FR-049**: An operator purge job MUST remove only entries past `retainUntil`, MUST run as a dry run in `dev`, and when enabled MUST append a checkpoint entry with the removed sequence range and the last removed hash so verification can start from it.

**Demo, tenancy and permissions**

- **FR-050**: The tenant MUST come only from the session (for operators, from the operator area's tenant selection authorized by the operator flag in the verified session, 013); every read and decision MUST verify that the request, run, asset, confirmation, notification and audit record belong to the active tenant and MUST return not found for other tenants, identical to a missing id.
- **FR-051**: A cross-tenant negative test suite MUST prove tenant A cannot read, list, decide, confirm, export, verify, or receive notifications about tenant B's requests, audit records or chain, that the audit viewer never lists tenant B items, and that tenant sessions cannot reach the operator audit operations.
- **FR-053**: Demo sessions (fixed tenant `t-umkm-busari`) MUST be allowed to approve by export (download, ZIP and share) and revise, confirm MAJOR items during the export action, read notifications and the audit viewer, and export audits; they MUST be refused any retention or purge operation. This extends the 001 demo allowlist and, for approval-time confirmations, supersedes the 008 refusal of standalone demo confirmations.

**Observability, i18n and UI**

- **FR-054**: Every decision, seal, export and verification MUST emit spans with `jagarupa.*` attributes (tenant, run, request, state, action, round, open item count, wait time) and no personal data, notes or reasons.
- **FR-055**: All UI copy, state labels, reason chips, error messages and PDF labels MUST live in the Bahasa and English message files; the seller approval is mobile-first and the audit viewer works on phone and desktop, on the Fluent 2 pure-flat design system without shadows, gradients, sparkle icons or emoji as icons.
- **FR-056**: Reasons and revision notes MUST be stored as tenant business data, shown only within the tenant (and to platform operators in audit views), and never sent to models, events, logs or telemetry.

Removed by descope (2026-09-30): FR-016, FR-017, FR-018, FR-019, FR-020, FR-021, FR-023, FR-024, FR-025, FR-028, FR-029, FR-035, FR-036, FR-043, FR-052 (enterprise submit and review, separation of duties, send back and reject comments, resubmit rounds, Marketing sign-off setting, Compliance waivers, rule-by-rule review report, bank process gates `REG-AUD-01` and `REG-HITL-01`, approval queue, Marketing and Designer export refusal, bank demo personas).

### Key Entities

- **Approval Request**: id, run, result, brand, run starter, state, round, eligible assets with frozen content hashes per round, excluded assets with reasons, `revisionOf`, decisions, etag; one per campaign result.
- **Decision**: action, person, display name, role, time, round, from and to state, method and export targets (approve by export), reason chips and note, acknowledgements, confirmation ids touched.
- **Revision Reason Catalog**: localized chip ids and labels, with optional mapping to 006 reason chips.
- **Asset Audit Record**: the sealed, self-contained record of one approved asset (FR-040), part of the audit chain.
- **Audit Entry (chained)**: every 001 audit entry extended with sequence number, previous hash, hash and `retainUntil`; special kinds `chain.genesis` and `chain.checkpoint`.
- **Chain Head**: per-tenant pointer to the latest sequence number and hash.
- **Notification**: recipient person, tenant, kind, result link, title key and parameters, created time, read time.

Removed by descope (2026-09-30): Review Comment, Waiver, Workflow Policy (tiered), Demo Persona.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A seller downloads or shares a result without open items in at most 2 taps and under 10 seconds from opening the result on a mid-range Android phone on 4G, with the approval recorded and the audit records sealed before the files are delivered.
- **SC-003**: 100% of approved assets have a sealed asset audit record containing every FR-040 field, and 0 assets are approved or exportable without one.
- **SC-004**: 0 BLOCKER findings are confirmed or ignored by gating across the test suite.
- **SC-005**: 0 assets reach `approved` through any path other than the owner's explicit download, ZIP or share action (including the MCP save operation and direct service calls), and 100% of approve-by-export decisions carry a method, verified by contract and integration tests.
- **SC-006**: Chain verification detects 100% of injected tampering cases (changed content, deleted entry, inserted entry, reordered entries) at the correct first position, and reports intact for untouched chains.
- **SC-007**: JSON audit exports are produced in under 5 seconds and PDF exports in under 10 seconds for a request of up to 8 assets, and 100% of JSON exports validate against the frozen schema.
- **SC-008**: "Promo siap dicek" notifications appear to the owner within 10 seconds of the request being created in 95% of cases.
- **SC-009**: The cross-tenant suite passes with 0 leaks across requests, notifications, audit records, exports, chain verification and operator audit operations.
- **SC-010**: The approval view and the audit viewer list load in under 2 seconds for a tenant with 500 requests.
- **SC-011**: A judge completes the seller story (share or download as Bu Sari, which approves, open the audit record, export PDF) in under 3 minutes using demo login.

Removed by descope (2026-09-30): SC-002.

## Assumptions

- There is no separate approve step (user, 2026-09-30): the explicit download, ZIP or share action is the approval; the web export flow calls this feature's decision operation before requesting files from 009.
- Approval happens after the run has ended through separate api operations, not by pausing the workflow (doc 12 recommendation); the run event stream is not reopened and approval changes are not sent as run events.
- Reason chips for revise reuse the 006 chip ids where they map (`terlalu_ai`, `warna_norak`, `produknya_beda`, `kurang_lokal`, `terlalu_ramai`, `teks_tidak_natural`) plus revise-only chips (`harga_salah`, `teks_kurang_pas`, `ganti_gaya`, `lainnya`).
- Tenants are single-seller: the `owner` is the only tenant role and the only approver.
- The PDF export is a readable rendering of the JSON export; the JSON export and the stored chain are the evidence of record.
- 008 already records owner confirmations; this feature calls its confirmation operation instead of storing a second kind of record.
- The 5-year retention period is data and is unverified for legal sufficiency ("advice, not legal clearance").
- Library indexing of approved assets reuses the 003 verbalization and embedding pipeline at 0 credits, with usage recorded in the ledger.
- The hackathon runs one api replica (00-conventions), so per-tenant chain writes can be serialized in process with an optimistic check on the chain head.

## Out of Scope

- Brand health and operations dashboards, including approval lead time charts (013).
- MCP tools, including the `save_asset` tool itself (011); this feature only guarantees that saving never sets approved.
- Email, WhatsApp, Teams or push notifications; only in-app notifications.
- Revoking or recalling an approval after it is granted, and re-checking approved assets when a rules pack changes.
- Partial approval of some assets of a request while others stay pending.
- Multi-step Marketing and Compliance approval, separation of duties, Compliance waivers, Marketing final sign-off, the Compliance approval queue, bank demo personas and tiered retention (hard-removed with banking and enterprise on 2026-09-30).
- Anchoring chain checkpoints in write-once storage, a dedicated create-only data role for the audit store, and re-signing composed files with a C2PA certificate (pilot).
- Legal hold and regulator-facing portals; external auditors use exports.
- Publishing to social or marketplace platforms (JagaRupa never auto-publishes).
