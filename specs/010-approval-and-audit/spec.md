# Feature Specification: Human Approval and Audit Trail

**Feature Branch**: `010-approval-and-audit`

**Created**: 2026-09-30

**Status**: Draft

**Input**: User description: "Human approval and audit trail. UMKM: single seller confirm (approve / revise with reason chips back to Studio) on mobile. Enterprise: multi-step workflow Marketing submit > Compliance review with rule-by-rule report (GuardianVerdict + rules findings), approve / send back with comments / waiver on MAJOR findings (recorded reason, never on BLOCKER), optional Marketing final sign-off; separation of duties (submitter cannot approve own asset), notifications in-app, approval states and transitions frozen. Approval unlocks export/share (009) and marks asset approved (only human approval sets approved; MCP save_asset never does). Immutable append-only audit record per final asset: brief, library assets used, rules and pack versions checked, model and image engine versions, Guardian/Slop findings and scores, loops, waivers and confirmations, approver identities and timestamps, cost, C2PA/IPTC lineage, tenant; audit viewer and export (PDF/JSON) for Compliance; tamper-evidence (hash chain) and retention policy; approval queue page for Compliance; cross-tenant tests. Out of scope: dashboards (013), MCP (011)."

## Overview

JagaRupa never publishes on its own: a person always decides (constitution V, guardrail layer G8). This feature is that decision point and the record that proves it. It implements the save and approval hook frozen by feature 006, turns the campaign result into an approval request, gates the export and share actions of feature 009, and seals an immutable audit record for every approved asset.

Two tiers use one workflow engine with tier differences as data. A UMKM seller sees one step on her phone: "Setujui" (approve) or "Revisi" (revise with reason chips, back to the Studio). A bank uses a multi-step workflow: Marketing submits, Compliance reviews a rule-by-rule report built from the Guardian verdicts (007) and the rules findings and confirmations (008), then approves, sends back with comments, or rejects; MAJOR findings need a recorded confirmation or a Compliance waiver with a reason, BLOCKER findings can never be waived; an optional Marketing final sign-off closes the loop. The submitter can never approve their own asset. Reviewers are told about work in the app.

Every audit entry of a tenant is appended to a hash chain so tampering is detectable, and approved assets get a self-contained audit record (brief, library assets, rules and pack versions, models and engine, Guardian and Slop scores and findings, loops, confirmations and waivers, approvers and times, cost, provenance lineage, tenant) that Compliance can view and export as JSON or PDF.

Depends on: feature 001 (tenancy from the session, roles `owner`, `marketing`, `designer`, `compliance`, `admin`, tenant settings, audit entries in the `audit` container, error envelope, i18n, seller PWA and console shells, demo identity and demo policy in `internalFetch`), feature 002 (`dev` environment, Cosmos containers `approvals` and `audit` with hierarchical keys `/tenantId`, `/id`), feature 003 (library assets, tombstones, shared index `assets-idx` with a kind field), feature 005 (engine requested and served, raw generations with their C2PA manifest), feature 006 (campaign result with `approval` field, save and approval hook `SaveApprovalHook.save(ctx, result, audit)`, run audit data FR-058, reason chips and preset weights, Studio prefill, replays), feature 007 (Guardian report with in-loop and final verdicts, Slop scores, safety results, process gates reported `delegated`), feature 008 (rule findings, open MAJOR list, rule confirmations with `final`, `pending_countersign`, `countersigned`, reason catalogs, pack ids and versions), feature 009 (composed assets with content hashes, lineage and IPTC markers, listing pack with export actions locked until approval).

Sources of truth: `docs/research/business/03-personas-and-jtbd.md` (Rina, Dimas, Sari Compliance, Fajar; human sign-off always mandatory, D2; journey stages 8 and 9), `docs/research/business/04-regulatory-and-brand-rules.md` (POJK 22/2023 Pasal 32 ayat 3 documentation duty, OJK AI governance human oversight, severity definitions, `REG-AUD-01`, `REG-HITL-01`, open question Q3 on waivers), `docs/research/assets/brand-book-spec.md` (approvers Head of MarComm and Compliance, record of brief, prompts, versions, Guardian report and approver for every published asset), `docs/research/technical/16-eval-and-observability.md` (`jagarupa.*` attributes), `docs/research/technical/13-guardrails-and-safety.md` (G8 human approval, approved assets to Blob and the index, safety audit), `docs/research/technical/10-foundry-image-models.md` (C2PA manifest on raw output, IPTC on composed files, lineage in Cosmos), `docs/research/business/07-umkm-segment.md` (seller confirms, MAJOR needs a tap to confirm), `docs/research/technical/12-agent-framework-and-service.md` (approval as a separate endpoint, not a paused workflow), `docs/research/99-synthesis.md` (approval workflow and audit trail Must, multi-step roles Should, demo storyline "Sari approves, audit export").

### Terms

- **Approval request**: the unit a person decides on. One request per campaign result, covering every composed asset of that result that is eligible for approval. Identified `ap-<id>`.
- **Approval state**: one of the frozen states `pending_approval`, `in_review`, `awaiting_signoff`, `changes_requested`, `approved`, `rejected`, `withdrawn`; results that can never be approved (replays, results without composed assets) show `not_applicable`.
- **Workflow policy**: tier data that defines the steps. UMKM: one step, the owner decides. Enterprise: Marketing submits, Compliance reviews, and, when the tenant setting "Require Marketing final sign-off" is on, a Marketing member signs off.
- **Round**: one pass of a request through review; a resubmission after a send back starts a new round.
- **Decision**: a recorded action on a request (submit, resubmit, approve, sign off, send back, reject, withdraw, seller approve, seller revise) with person, role, time, round and comment or reason chips.
- **Eligible asset**: a composed asset of the result with status `composed`, a final gate verdict, and no open BLOCKER finding.
- **Open item**: something that blocks approval: an open MAJOR finding without a confirmation, a confirmation still `pending_countersign`, or a safety result of severity 2 not yet acknowledged by the approver.
- **Waiver**: a Compliance member's recorded acceptance of an open MAJOR finding during review, with a reason from the rule's reason catalog or a short text; stored as a 008 rule confirmation made by Compliance (status `countersigned`). Countersigning an existing `pending_countersign` confirmation is the other way Compliance clears a MAJOR item. BLOCKER findings can never be waived.
- **Separation of duties**: the person who submitted the request or started its run cannot take the review decision (approve, send back, reject) on it.
- **Asset audit record**: the immutable, self-contained record sealed for each approved asset at approval time.
- **Audit chain**: the per-tenant, append-only sequence of all audit entries (001 entries, 008 and 009 entries, decisions, asset audit records), where each entry carries the hash of the previous one.
- **Retention policy**: tier data that sets how long audit entries are kept (`retainUntil`).
- **Approval queue**: the Compliance work list of requests in review.
- **Notification**: an in-app message to a person about a request that needs their action or changed state.

## Clarifications

### Session 2026-09-30

- Q: What is the unit of approval: each composed channel asset, or the whole campaign result? → A: One approval request per campaign result covering all of its eligible composed assets; decisions apply to the whole set; assets that are blocked or missing are listed as excluded and never approved; an asset audit record is still sealed per approved asset (assumed, pending user review).
- Q: How does the optional Marketing final sign-off work? → A: An enterprise tenant setting "Require Marketing final sign-off" (default off, changed by an Admin, audited); when on, a Compliance approval moves the request to `awaiting_signoff` and any active Marketing member, including the submitter, signs off or sends it back; separation of duties applies to the Compliance review decision only (assumed, pending user review).
- Q: How can the single demo identity show the bank approval without breaking separation of duties? → A: In the bank demo tenant the demo session offers two demo personas, "Rina (Marketing)" and "Sari (Compliance)", each a distinct seeded demo person with one role; switching persona reissues the demo session like a tenant switch; separation of duties is enforced normally; approval decisions, waivers made during review and audit exports are on the demo allowlist, while workflow settings and retention changes stay refused (assumed, pending user review).
- Q: How long are audit entries and asset audit records kept? → A: Tier data: enterprise 10 years, UMKM 5 years from the entry time; no tenant role can delete or shorten them; deleting library assets or composed files never deletes audit entries; after expiry, entries are removed only by an operator purge job that runs as a dry run in `dev` and writes a chain checkpoint entry (assumed, pending user review).
- Q: How strong must tamper evidence be in this feature? → A: A per-tenant hash chain over every audit entry, verified on demand and on every export, with the chain position and head hash printed in every export; the service has no update or delete path for audit entries; anchoring checkpoints in write-once storage is pilot scope (assumed, pending user review).

## User Scenarios & Testing *(mandatory)*

### User Story 1 - UMKM seller approves or revises her result on the phone (Priority: P1)

Bu Sari's keripik campaign finishes with two composed assets (Instagram feed and WhatsApp Status) that passed the final gate. The result screen shows the assets, a one-line summary of the checks in plain Bahasa ("Semua pemeriksaan lolos" or the list of items needing attention) and two buttons: "Setujui" and "Revisi". One MAJOR item remains (a nutrition claim), so before approving she taps it, picks the reason "klaim sudah disetujui BPOM" and confirms. She taps "Setujui"; the listing pack unlocks immediately and she shares to WhatsApp. On another run she taps "Revisi", picks the chips "warna norak" and "teks kurang pas", adds a short note, and lands in the Studio with the same brief prefilled and her feedback attached; the new run is linked to the old request.

**Why this priority**: The seller is the primary customer and approval is the last step before any export; without it the 009 listing pack stays locked. It is the single approve path that the synthesis marks Must.

**Independent Test**: On `dev`, as the owner of `t-umkm-busari`, finish one campaign run (1 image run), approve it on a mobile browser and verify the request state `approved`, unlocked download and share, the sealed asset audit records, and that the approved assets appear in the library as approved campaign assets; then revise a second result (or the replay-free fixture result) and verify `changes_requested`, the Studio prefill and the link to the new run.

**Acceptance Scenarios**:

1. **Given** a campaign result with eligible assets and no open items, **When** the owner taps "Setujui", **Then** the request becomes `approved` in at most 2 taps from the result screen, export and share unlock, and one asset audit record per approved asset is sealed.
2. **Given** an open MAJOR finding, **When** the owner opens the approval, **Then** "Setujui" is disabled and the item shows the rule in plain Bahasa, the evidence, the reason choices from the rule's catalog and the advice label when the rule is unverified; after confirming with a reason, the confirmation is `final` and "Setujui" becomes enabled.
3. **Given** a result whose asset has an open BLOCKER finding, **When** the owner opens the approval, **Then** that asset is shown as "tidak bisa disetujui" with the rule and the fix; if no eligible asset remains, only "Revisi" is offered.
4. **Given** the owner taps "Revisi", **When** she picks at least one reason chip (optional note up to 200 characters) and continues, **Then** the request becomes `changes_requested`, the Studio opens prefilled from the same brief with the chips and note shown as revision feedback, the chips feed the 006 preset preferences, and a run started from there is linked as a revision of the request.
5. **Given** a request in `changes_requested`, **When** the owner returns to it and taps "Setujui", **Then** it can still be approved if its assets are unchanged and have no open items.
6. **Given** a safety result of severity 2 on an asset, **When** the owner approves, **Then** she must first tick "Saya sudah memeriksa gambar ini" and the acknowledgement is recorded with the decision.
7. **Given** a replay run ("Putar ulang"), **When** its result is shown, **Then** approval shows `not_applicable` and no approve or revise action exists.

---

### User Story 2 - Bank asset goes from Marketing submit to Compliance decision with a rule-by-rule report (Priority: P1)

Rina (Marketing) at Bank Nusantara Prima finishes a Tabungan Prima Muda run with three composed assets. She reviews the result, adds a note for Compliance and taps "Ajukan ke Compliance". Sari (Compliance) opens the request from her queue and sees, per asset, the preview, the brand score and Slop score with their pass marks, every hard gate, and every finding grouped by severity with rule id, title, evidence (region on the image or quoted text), legal source, pack id and version, verified flag or advice label, and the confirmation status. She comments on one finding, countersigns Rina's pending MAJOR confirmation, and approves. Had she found a problem, she would send the request back with a comment; Rina would then resubmit after changes or start a revision run. Rina cannot approve her own request even though she also holds a Compliance role in another context.

**Why this priority**: The Compliance decision with evidence is the enterprise differentiator (persona D1, P3) and is in the judge storyline ("Sari approves"). Human compliance approval before publication is the BLOCKER rule `REG-HITL-01`.

**Independent Test**: On `dev`, in `t-bank-nusantara-prima`, have one member with the Marketing role submit a result and a different member with the Compliance role review it; verify the report content against the 007 and 008 records, the state transitions `pending_approval` to `in_review` to `approved`, a send back and resubmit round, and that every review decision attempt by the submitter is refused.

**Acceptance Scenarios**:

1. **Given** an enterprise result in `pending_approval`, **When** a Marketing member submits it (optional note up to 1000 characters), **Then** the request becomes `in_review` in round 1, the eligible assets and their content hashes are frozen for the round, and every active Compliance member except the submitter and the run starter is notified.
2. **Given** a request in review, **When** a Compliance member opens it, **Then** the report shows for every eligible asset the final gate verdict (brand score and pass mark, Slop score and gate, hard gates with pass, fail, delegated or not evaluated) and every finding from the final gate, the copy checks and the rules checks with rule id, severity, title, evidence, legal source, pack id and version, verified flag, fix hint and confirmation status, and lists excluded assets with their reason.
3. **Given** the reviewer is the person who submitted the request or started its run, **When** they try to approve, send back or reject, **Then** the action is refused with `APPROVAL_SELF_REVIEW_FORBIDDEN`, the controls are hidden for them, and the attempt is audited.
4. **Given** open items remain (unconfirmed MAJOR, `pending_countersign` confirmation, unacknowledged severity 2 safety result), **When** the reviewer tries to approve, **Then** the approval is refused with `APPROVAL_OPEN_ITEMS` listing them.
5. **Given** a reviewer sends the request back with a comment of 10 to 1000 characters (plus optional comments on findings or assets), **When** it is saved, **Then** the request becomes `changes_requested`, the submitter is notified, and the comments are shown in the request history.
6. **Given** a request in `changes_requested`, **When** a Marketing member resubmits it with a reply comment, **Then** round 2 starts in `in_review` with the current asset hashes; **When** instead a revision run is started from the Studio and its result is submitted, **Then** the new request links `revisionOf` to the old one and the old one becomes `withdrawn` with reason `superseded`.
7. **Given** a reviewer rejects the request with a reason of 10 to 1000 characters, **When** it is saved, **Then** the request becomes `rejected` (terminal), export stays locked for good, and the submitter is notified.
8. **Given** a Compliance approval and the sign-off setting off, **When** it is saved, **Then** the request becomes `approved`, the 009 export unlocks, and asset audit records are sealed.

---

### User Story 3 - Every approved asset has an immutable audit record that Compliance can view and export (Priority: P1)

After approval, Sari opens "Jejak Audit" in the console, filters by date and brand, and opens the record of the Instagram feed asset. It shows, in one place: the brief and structured brief, the brand kit version, the library assets used (with their content hashes and consent status at use), rules packs and versions, rules fingerprint, channel catalog version, rubric and calibration versions, the models and deployments with reasoning effort, the image engine requested and served with its model version, the Guardian and Slop scores and all findings, loops used and loop cap, every confirmation, countersign and waiver with reason, every decision with person, role and time, the cost, the provenance lineage (raw generation with its C2PA manifest status, IPTC marker written, lineage reference and content hash of the composed file) and the tenant. She exports the request as JSON and as PDF for the internal audit file. Both show the chain position and a "Rantai utuh" check.

**Why this priority**: Constitution X requires an audit record for every final asset, and POJK 22/2023 Pasal 32 ayat 3 requires banks to document marketing materials; Sari's job is "approve in minutes and prove it later".

**Independent Test**: After approving one run on `dev` in each demo tenant, open the audit viewer, verify every field listed in FR-040 against the source records of 003 and 005 to 009, export JSON and PDF, validate the JSON against the frozen `asset-audit-record.v1` schema, recompute the record hashes, and verify the chain.

**Acceptance Scenarios**:

1. **Given** a request becomes `approved`, **When** approval completes, **Then** one asset audit record per approved asset is written within 10 seconds, appended to the tenant's audit chain, and never changes afterwards.
2. **Given** a Compliance or Admin member (enterprise) or the owner (UMKM), **When** they open the audit viewer, **Then** they can list records by date range, brand, channel, approver, state and rule id, open a record with every FR-040 field, and see the full decision history of its request.
3. **Given** a record, **When** "Ekspor JSON" is chosen, **Then** a JSON document valid against `asset-audit-record.v1` (one record per approved asset plus the request history) is produced within 5 seconds with each record's hash, sequence number and previous hash; **When** "Ekspor PDF" is chosen, **Then** a readable Bahasa (or English) PDF with the same content and hashes is produced within 10 seconds.
4. **Given** a library asset used by an approved asset was later deleted (003 tombstone), **When** the record is viewed, **Then** the reference and content hash are still shown with "berkas sudah dihapus".
5. **Given** a Marketing or Designer member, **When** they open the audit viewer, **Then** they see the decision history of requests in their tenant but cannot export, and any export attempt is refused with `ROLE_FORBIDDEN`.
6. **Given** any export, **When** it is produced, **Then** an audit entry `audit.exported` is written with the request, format and actor.

---

### User Story 4 - Compliance clears MAJOR findings with a recorded waiver; BLOCKER never (Priority: P2)

In review, Sari sees two MAJOR items: Rina's confirmation of a superlative source (status "menunggu tanda tangan Compliance") and an unconfirmed MAJOR from the final gate. She countersigns the first. For the second she chooses "Beri pengecualian", picks the reason from the rule's catalog ("sumber independen tersedia") and saves. A BLOCKER finding on the story asset offers no waiver action; that asset is excluded and the request can still be approved for the other assets.

**Why this priority**: Constitution III (BLOCKER never overridable, MAJOR needs a recorded confirmation) and doc 04 Q3 (how waivers are recorded and by whom). It unblocks the enterprise decision in US2.

**Independent Test**: Prepare a run with one pending confirmation, one unconfirmed MAJOR and one BLOCKER on `dev`; as Compliance, countersign, waive, try to waive the BLOCKER through the api, and verify stored 008 confirmation records, audit entries, the refusal, and that approval becomes possible only after both MAJOR items are cleared.

**Acceptance Scenarios**:

1. **Given** a `pending_countersign` confirmation in a request in review, **When** a Compliance member (not the submitter) countersigns, **Then** the 008 confirmation becomes `countersigned` with their person and time, and the open item disappears.
2. **Given** an unconfirmed MAJOR finding, **When** a Compliance member waives it with a catalog reason (or "lainnya" with 10 to 300 characters), **Then** a 008 confirmation with role `compliance` and status `countersigned` is stored as the waiver, an audit entry is written, and the finding shows "Dikecualikan oleh Compliance".
3. **Given** a BLOCKER finding, **When** anyone tries to waive or confirm it through any path, **Then** it is refused with `RULE_NOT_OVERRIDABLE` and nothing is stored.
4. **Given** a MINOR or INFO finding, **When** it is shown, **Then** it has no waiver action and blocks nothing.
5. **Given** the submitter also holds the Compliance role, **When** they try to waive or countersign on their own request, **Then** it is refused with `APPROVAL_SELF_REVIEW_FORBIDDEN`.

---

### User Story 5 - Compliance works from an approval queue and everyone gets in-app notifications (Priority: P2)

Sari opens "Antrean Persetujuan" and sees the requests waiting for her team, oldest first: title, brand, channels, submitter, round, waiting time, number of open MAJOR items and a "sudah lewat 2 hari kerja" marker. She filters by brand and by "punya temuan MAJOR". The bell in the top bar shows 3 unread notifications; opening one takes her to the request. When she sends a request back, Rina's bell shows it within seconds.

**Why this priority**: Sari's pain is receiving assets "late and in bulk" with no overview; the queue and notifications cut review time. It is Should-level polish over US2.

**Independent Test**: With 25 seeded requests in varied states in the bank demo tenant on `dev`, open the queue as Compliance and verify ordering, filters, counts and pagination; submit a new request as Marketing and verify the Compliance member's unread count increases within 10 seconds; mark notifications read.

**Acceptance Scenarios**:

1. **Given** requests in `in_review`, **When** a Compliance member opens the queue, **Then** they see them oldest first with title, brand, channels, submitter, round, waiting time, open MAJOR count and an overdue marker after 2 working days, paginated 20 per page.
2. **Given** filters for state, brand, submitter, channel, open MAJOR and overdue, **When** applied, **Then** the list and counts update within 1 second.
3. **Given** a request is submitted or resubmitted, **When** it is saved, **Then** every active Compliance member of the tenant except the submitter and the run starter gets a notification within 10 seconds; sending back, rejecting, approving and awaiting sign-off notify the submitter (and, for sign-off, active Marketing members).
4. **Given** notifications, **When** a person opens the bell, **Then** they see the latest 50 with unread markers, can open the linked request, and can mark one or all as read; notifications carry only titles, states and links, never finding text or comments.
5. **Given** a Marketing, Designer or Admin member without the Compliance role, **When** they open the queue, **Then** they see only the requests of their tenant in read-only form, without review actions.
6. **Given** a UMKM owner, **When** a result becomes ready for approval, **Then** she gets an in-app notification "Promo siap dicek" linking to the result.

---

### User Story 6 - Tampering with the audit trail is detectable and retention is enforced (Priority: P2)

An operator edits one stored audit entry directly in the database to test the controls. When Sari opens the audit viewer, the chain check shows "Rantai rusak di entri #1284" with the first broken position, and any export states the break. Records carry a retention date: 10 years for the bank, 5 years for UMKM. No one in the tenant can delete an entry. The operator runs the purge job in dry-run mode; it lists what would be removed after retention and writes nothing in `dev`.

**Why this priority**: Constitution X and Sari's "defensible audit trail"; without tamper evidence the record is only a log.

**Independent Test**: On `dev`, seed a test tenant with 200 audit entries through the normal service path, verify the chain, alter one entry and delete another directly in the store, verify both breaks are reported at the right positions, then run the purge dry run and confirm it writes nothing.

**Acceptance Scenarios**:

1. **Given** any audit entry written by any feature through the shared audit service, **When** it is stored, **Then** it carries the tenant's next sequence number, the previous entry's hash, its own hash over its canonical content, and `retainUntil` from the tier retention policy.
2. **Given** an intact chain, **When** verification runs, **Then** it reports "Rantai utuh" with the entry count and head hash; **Given** an altered, inserted, reordered or deleted entry, **Then** it reports the first broken position and the kind of break.
3. **Given** any request to update or delete an audit entry through the service, **When** it arrives, **Then** no such operation exists; the only write is append.
4. **Given** a tenant role (including Admin and owner), **When** they look for a way to delete or edit audit entries or change retention, **Then** there is none.
5. **Given** the purge job, **When** it runs in `dev`, **Then** it is a dry run that lists entries past `retainUntil` and writes nothing; when enabled for pilot it removes only expired entries and appends a checkpoint entry carrying the removed range and the last removed hash so later verification starts from the checkpoint.

---

### User Story 7 - Bank requires a Marketing final sign-off after Compliance (Priority: P3)

The Admin of Bank Nusantara Prima turns on "Wajib tanda tangan akhir Marketing". From then on, after Sari approves, the request moves to "Menunggu tanda tangan akhir"; Rina (or another Marketing member) reviews the final set and signs off, which unlocks export. Rina could instead send it back with a comment, which returns it to `changes_requested`.

**Why this priority**: The brand book lists Head of MarComm and Compliance as approvers and persona P1 is the final approver, but the description marks the sign-off optional. It adds a step on top of US2.

**Independent Test**: Toggle the setting as Admin on `dev`, run a request through Compliance approval, verify `awaiting_signoff`, sign off as Marketing and verify `approved`; repeat with a send back from sign-off; verify the setting change is audited and that requests already in review keep the policy they started with.

**Acceptance Scenarios**:

1. **Given** the setting is on, **When** a Compliance member approves, **Then** the request becomes `awaiting_signoff`, export stays locked, and active Marketing members are notified.
2. **Given** `awaiting_signoff`, **When** any active Marketing member (including the submitter) signs off, **Then** the request becomes `approved` and asset audit records are sealed with both the Compliance approval and the sign-off.
3. **Given** `awaiting_signoff`, **When** a Marketing member sends it back with a comment, **Then** it becomes `changes_requested` and the next round needs a new Compliance review.
4. **Given** an Admin changes the setting, **When** it is saved, **Then** a 001 settings audit entry is written and only requests submitted after the change use the new policy.

---

### User Story 8 - Judges see the bank approval with two demo personas (Priority: P2)

A judge using demo login switches to Nusantara Prima. The account menu offers "Peran demo: Rina (Marketing)" and "Sari (Compliance)". As Rina the judge submits the result of a run; switching to Sari, the judge finds it in the queue, countersigns, approves and exports the audit as PDF. Trying to approve while still Rina shows the separation-of-duties message.

**Why this priority**: The demo storyline at 2:40 to 3:50 shows "Sari (Compliance) approves; audit export". The single 001 demo identity holds both roles, which would make separation of duties block the demo.

**Independent Test**: With demo login on `dev`, switch personas and run the full bank approval, verifying that decisions record the persona's person id and role, that the self-review refusal appears as Rina, and that workflow settings changes are refused for demo sessions.

**Acceptance Scenarios**:

1. **Given** a demo session on `t-bank-nusantara-prima`, **When** the judge picks a persona, **Then** the session is reissued for that demo person (Rina: Marketing only; Sari: Compliance only) within 3 seconds and the choice is audited.
2. **Given** a demo session, **When** it submits, reviews, countersigns or waives during review, signs off, or exports the audit, **Then** these actions are allowed; **When** it changes the sign-off setting or anything about retention, **Then** it is refused like other demo mutations.
3. **Given** a demo session on `t-umkm-busari`, **When** the account menu opens, **Then** no persona choice is shown and the owner approval of US1 works.

---

### Edge Cases

- Assets change after submission (re-compose, post fix): the frozen content hashes no longer match; approve and sign off are refused with `APPROVAL_STALE`; the request must be resubmitted (enterprise) or reopened (UMKM, the result screen reloads the current assets).
- Two reviewers act on the same request at once: the first decision wins; the second is refused with `APPROVAL_CONFLICT` and sees the new state.
- The only Compliance member of a tenant is also the submitter: the request cannot be reviewed; the request view says "Tidak ada peninjau Compliance lain" and Admins are notified to add a reviewer.
- A member loses the Compliance role or is removed while a request is in review: their earlier decisions stay valid in history; they cannot act further.
- A rules pack gets a new version after submission: the review and the audit record use the versions snapshotted by the run; the report shows a notice "Ada versi aturan yang lebih baru" but no re-check is run in this feature.
- A run ended `partial` without composition, `failed`, or `cancelled`: no eligible asset; approval shows `not_applicable` with the reason.
- The final gate verdict of an asset is missing: the asset is excluded with reason "Pemeriksaan akhir belum lengkap".
- All assets are excluded (BLOCKER or missing verdict): approve is not offered; only revise (UMKM) or send back and reject (enterprise).
- A decision arrives for a request of another tenant or a guessed id: not found (`NOT_FOUND`), identical to a missing id.
- A demo persona switch is attempted on a non-demo session or outside the bank demo tenant: refused.
- Comments or revision notes contain a phone number, URL or abusive text: comments are stored as tenant business data, shown only to tenant members, never sent to models, events, logs or telemetry; length limits apply.
- The approved-asset library entry fails to index: approval still succeeds and is not rolled back; the library entry retries and shows "sedang diproses".
- Audit write fails during approval: the approval is not committed; the person sees an error and can retry; no approved state exists without its asset audit records.
- Chain verification finds a break: viewing and exporting still work; the break is printed on every export and shown as a warning banner; nothing is repaired automatically.
- A UMKM seller has more than 200 approved assets: the audit viewer paginates; exports are per request.
- A revision run from a revised request is itself revised: the chain of `revisionOf` links is kept and shown as "Revisi ke-2".

## Requirements *(mandatory)*

### Functional Requirements

**Approval requests and the frozen state machine**

- **FR-001**: The system MUST implement the 006 save and approval hook so that every campaign result with at least one composed asset creates exactly one approval request in state `pending_approval`, idempotent per result; replay results and results without composed assets MUST show `not_applicable` and never get a request.
- **FR-002**: The approval states MUST be exactly `pending_approval`, `in_review`, `awaiting_signoff`, `changes_requested`, `approved`, `rejected`, `withdrawn`, with `not_applicable` as a display value only; `approved`, `rejected` and `withdrawn` MUST be terminal.
- **FR-003**: The allowed transitions, actions and the roles allowed to take them MUST be defined in one frozen, versioned state machine definition, checked by a contract test against the implementation: UMKM `pending_approval` or `changes_requested` to `approved` (owner, seller approve) or to `changes_requested` (owner, seller revise); enterprise `pending_approval` to `in_review` (marketing, submit); `in_review` to `approved` or `awaiting_signoff` (compliance, approve), to `changes_requested` (compliance, send back), to `rejected` (compliance, reject); `awaiting_signoff` to `approved` (marketing, sign off) or `changes_requested` (marketing, send back); `changes_requested` to `in_review` (marketing, resubmit); `pending_approval` or `changes_requested` to `withdrawn` (marketing or owner, withdraw; or system, superseded by a revision). Any other action MUST be refused with `APPROVAL_INVALID_TRANSITION`.
- **FR-004**: The workflow policy MUST be tier data resolved into the request when it is created or submitted (UMKM single step; enterprise submit, Compliance review, optional Marketing sign-off per the tenant setting); the engine MUST NOT branch on tier outside this data.
- **FR-005**: Each request MUST record: run, result, brand, tier, policy snapshot, submitter, run starter, current state, round number, eligible assets with content hashes frozen per round, excluded assets with reasons, `revisionOf` link, and an append-only list of decisions with person, role, time, round, action, comment or reason chips, acknowledgements and the confirmations or waivers touched.
- **FR-006**: The result `approval` field (006) MUST mirror the request state so the 009 export gate reads it; the value `approved` MUST be written only by this feature's decision service.
- **FR-007**: Decisions MUST use optimistic concurrency on the request: a decision based on a stale state or round MUST be refused with `APPROVAL_CONFLICT`.

**Eligibility and gating**

- **FR-008**: An asset MUST be eligible only when its 009 status is `composed`, it has a final gate verdict (007), and the latest final verdict has no BLOCKER finding; others MUST be listed as excluded with the reason and MUST never be approved or unlocked.
- **FR-009**: Approve, seller approve and sign off MUST be refused with `APPROVAL_NO_ELIGIBLE_ASSETS` when no eligible asset exists, and with `APPROVAL_STALE` when the content hash of any eligible asset differs from the hash frozen for the round.
- **FR-010**: Approve and seller approve MUST be refused with `APPROVAL_OPEN_ITEMS` (listing them) while any open item exists: an open MAJOR finding (from copy checks, rules checks or the final gate of an eligible asset) without a confirmation, an enterprise confirmation still `pending_countersign`, or a safety result of severity 2 on an eligible asset without an acknowledgement by the acting person.
- **FR-011**: Approval MUST NOT depend on MINOR or INFO findings.

**UMKM seller confirm**

- **FR-012**: On the seller surface, the result screen MUST show the eligible assets, a plain Bahasa summary of the checks, open items with the rule in plain words, evidence, reason choices and the advice label for unverified rules, and the actions "Setujui" and "Revisi"; approving without open items MUST take at most 2 taps from the result screen.
- **FR-013**: The owner MUST be able to confirm an open MAJOR finding from the approval screen with a reason from the rule's catalog (or "lainnya" with 10 to 300 characters) through the 008 confirmation service, producing a `final` confirmation.
- **FR-014**: "Revisi" MUST require at least one reason chip from a localized revision reason catalog (data, not code) and accept an optional note of up to 200 characters; it MUST set the request to `changes_requested`, open the Studio prefilled from the same brief with the chips and note shown as revision feedback, forward chips that map to 006 reason chips to the 006 preference update, and link any run started from that prefill as a revision (`revisionOf`) of the request.
- **FR-015**: A new run started from a revision MUST be admitted and charged like any other run (006); revising MUST NOT spend credits by itself.

**Enterprise submit, review and sign-off**

- **FR-016**: Only members with the Marketing role MUST be able to submit, resubmit and withdraw enterprise requests; submit and resubmit MUST accept an optional note of up to 1000 characters and freeze the eligible assets and content hashes for the round.
- **FR-017**: Only members with the Compliance role MUST be able to approve, send back or reject a request in `in_review`, and to countersign or waive during review.
- **FR-018**: Separation of duties (enterprise tenants): the person who submitted the request (any round) or started its run MUST NOT approve, send back, reject, countersign or waive on it, regardless of their roles; such attempts MUST be refused with `APPROVAL_SELF_REVIEW_FORBIDDEN` and audited, and the controls MUST be hidden for them.
- **FR-019**: When no active Compliance member other than the submitter and run starter exists, the request view MUST say so and the tenant's Admins MUST be notified once per request.
- **FR-020**: Send back MUST require a comment of 10 to 1000 characters; reject MUST require a reason of 10 to 1000 characters; approve MAY carry a comment; reviewers MAY add comments of up to 1000 characters on the request, on an asset or on a finding (by rule id and finding fingerprint) while it is in review.
- **FR-021**: Resubmit MUST start a new round with the current eligible assets and hashes and MUST require a reply comment of 10 to 1000 characters; open items cleared in earlier rounds MUST stay cleared unless their finding changed.
- **FR-022**: When the result of a revision run is submitted, the request it revises MUST become `withdrawn` with reason `superseded` in the same operation.
- **FR-023**: Each enterprise tenant MUST have a setting "Require Marketing final sign-off" (default off) that only Admins can change, audited through the 001 settings audit; the value MUST be snapshotted into the request at submit time.
- **FR-024**: With sign-off required, Compliance approval MUST move the request to `awaiting_signoff`; any active Marketing member, including the submitter, MUST be able to sign off (to `approved`) or send back with a comment (to `changes_requested`).

**Waivers and confirmations**

- **FR-025**: A Compliance reviewer MUST be able to clear an open MAJOR item either by countersigning an existing `pending_countersign` 008 confirmation or by recording a waiver: a 008 confirmation with role `compliance`, stage of the finding, status `countersigned`, and a reason from the rule's reason catalog or "lainnya" with 10 to 300 characters.
- **FR-026**: BLOCKER findings MUST NOT be waivable, confirmable or excludable from gating by any role or path; attempts MUST be refused with `RULE_NOT_OVERRIDABLE` and store nothing.
- **FR-027**: Every confirmation, countersign and waiver used by a request MUST be listed in the request, in the review report and in the asset audit records with rule id, pack id and version, severity, finding fingerprint, reason, person, role, time and countersign data.

**Rule-by-rule report**

- **FR-028**: The review report MUST aggregate, per eligible and excluded asset: preview through a per-file read link, final gate verdict (brand score and pass mark, Slop score and band, judge used, hard gates with status including `delegated`), and every finding from the final gate, copy checks and rules checks with rule id, severity, bilingual title, evidence (region, quote or metric), legal source, pack id and version, verified flag with the advice label, fix hint and confirmation or waiver status; it MUST also show the in-loop verdict history (loops used and cap) and the run's rules snapshot versions.
- **FR-029**: The report MUST mark the process gates owned by this feature (`REG-AUD-01` asset record saved before approval, `REG-HITL-01` human approval before publish) as satisfied only when the request is `approved` and the asset audit record exists.

**Export gate and approved assets**

- **FR-030**: Download, ZIP and share (009) MUST unlock only for assets marked approved by this feature (the eligible assets of a request in `approved`); excluded assets of an approved request MUST stay locked; `awaiting_signoff`, `rejected`, `withdrawn` and every other state MUST keep them locked.
- **FR-031**: On approval, each approved composed asset MUST be marked approved with the request id and time, and the approved asset and its picked base candidate MUST be added to the tenant library as approved campaign assets and to the shared index with the approved kind so they become style references and "find similar" results (006, 003); indexing failures MUST retry without undoing the approval.
- **FR-032**: No path other than a human decision through this feature MUST set an asset or result to approved; the save operation used by the MCP server (011) and any other service MUST NOT accept or set an approved flag, and the stored approved flag MUST be ignored if supplied by any request.

**Notifications**

- **FR-033**: The system MUST create in-app notifications for: result ready for approval (UMKM owner), submitted and resubmitted (active Compliance members except the submitter and run starter), sent back, rejected and approved (submitter), awaiting sign-off (active Marketing members), no available reviewer (Admins).
- **FR-034**: Notifications MUST be visible within 10 seconds, list the latest 50 per person with unread state, link to the request, support mark one and mark all as read, and contain only titles, states, counts and links, never comments, reasons or finding text; they MUST be scoped to the person and the active tenant.

**Approval queue**

- **FR-035**: The console MUST offer an approval queue listing requests of the active tenant with title, brand, channels, submitter, round, state, waiting time, open MAJOR count and an overdue marker after 2 working days in `in_review` (Monday to Friday, Asia/Jakarta, no holiday calendar), default filter `in_review`, oldest first, 20 per page.
- **FR-036**: The queue MUST filter by state, brand, submitter, channel, open MAJOR present and overdue, and MUST show review actions only to Compliance members who are not blocked by separation of duties.

**Asset audit record**

- **FR-037**: When a request becomes `approved`, the system MUST seal one asset audit record per approved asset in the same operation; the approval MUST NOT be committed if sealing fails.
- **FR-038**: Asset audit records MUST be immutable: no update or delete operation MUST exist in the service for them or for any other audit entry.
- **FR-039**: An asset audit record MUST be self-contained (copying values, not only referencing mutable documents) so it stays complete when runs, events (7-day expiry), library assets or files are later removed.
- **FR-040**: An asset audit record MUST contain: tenant id, tenant name and tier; brand and brand kit version; request id, run id, result id, candidate id and round count; the brief and structured brief as submitted; library assets used with ids, roles, categories, content hashes and consent status at use; rules pack ids and versions, rules fingerprint, channel catalog and pack group versions, rubric id and version, Slop definition version and Guardian calibration version; models and deployments used with reasoning effort; image engine requested and served with model version and whether a fallback happened; generations and composite records by reference with hashes; in-loop and final Guardian verdicts with brand score, Slop score, pass marks, gates and all findings with rule ids, severities and evidence references; loops used and loop cap; every confirmation, countersign and waiver (FR-027); every decision with person id, display name, role and time; safety results and acknowledgements; cost in credits, IDR and estimated USD; provenance lineage (raw generation reference with C2PA manifest presence, IPTC `DigitalSourceType` written, lineage reference, composed file content hash, format, size, channel); chain sequence, previous hash, own hash and `retainUntil`.
- **FR-041**: Personal data in audit records MUST be limited to person id, display name and role; email addresses MUST NOT be stored in asset audit records or exports.

**Audit viewer and export**

- **FR-042**: The audit viewer MUST be available to enterprise Compliance and Admin members and to the UMKM owner for their own tenant, listing asset audit records with filters (date range, brand, channel, approver, state, rule id) and paging, and showing a record with all FR-040 fields and the request history.
- **FR-043**: Marketing and Designer members MUST see the decision history of their tenant's requests but MUST NOT open the audit viewer's export; export attempts MUST be refused with `ROLE_FORBIDDEN`.
- **FR-044**: Export MUST be per request, in JSON (canonical, valid against the frozen `asset-audit-record.v1` export schema, including each record's hash, sequence and previous hash plus the chain verification result and head hash) within 5 seconds, and in PDF (same content, Bahasa or English per the viewer's language, hashes printed) within 10 seconds; the JSON export is the authoritative form.
- **FR-045**: Every export MUST write an audit entry `audit.exported` with request, format and actor.

**Tamper evidence and retention**

- **FR-046**: Every audit entry of a tenant, from every feature, MUST be written through one shared audit service that assigns a gap-free per-tenant sequence number, the previous entry's hash and the entry's own SHA-256 hash over its canonical content; existing entries written before this feature MUST be covered by a per-tenant genesis entry that records their count and a hash over them.
- **FR-047**: Chain verification MUST recompute hashes and links for a tenant and report intact (count, head hash) or the first broken position and kind (content changed, link broken, sequence gap, duplicate); it MUST run on demand from the audit viewer and on every export.
- **FR-048**: Retention MUST be tier data (enterprise 10 years, UMKM 5 years) stamped as `retainUntil` on every entry; no tenant role MUST be able to delete, edit or shorten retention; deleting library assets, composed files or runs MUST NOT delete audit entries.
- **FR-049**: An operator purge job MUST remove only entries past `retainUntil`, MUST run as a dry run in `dev`, and when enabled MUST append a checkpoint entry with the removed sequence range and the last removed hash so verification can start from it.

**Demo, tenancy and permissions**

- **FR-050**: The tenant MUST come only from the session; every read and decision MUST verify that the request, run, asset, confirmation, notification and audit record belong to the active tenant and MUST return not found for other tenants, identical to a missing id.
- **FR-051**: A cross-tenant negative test suite MUST prove tenant A cannot read, list, decide, comment, waive, countersign, export, verify, or receive notifications about tenant B's requests, audit records or chain, and that the approval queue and audit viewer never list tenant B items.
- **FR-052**: In the bank demo tenant, demo sessions MUST offer two demo personas (Rina, Marketing only; Sari, Compliance only), each a distinct seeded demo person; a demo session entering the bank demo tenant MUST start as Rina; switching MUST reissue the demo session within 3 seconds and be audited; the choice MUST NOT exist for non-demo sessions or other tenants.
- **FR-053**: Demo sessions MUST be allowed to take approval decisions, clear MAJOR items during review or seller approval, switch demo persona, read the queue, notifications and audit viewer, and export audits; they MUST be refused changing the sign-off setting and any retention or purge operation. This extends the 001 demo allowlist and, for approval-time confirmations, supersedes the 008 refusal of standalone demo confirmations.

**Observability, i18n and UI**

- **FR-054**: Every decision, waiver, seal, export and verification MUST emit spans with `jagarupa.*` attributes (tenant, tier, run, request, state, action, round, open item count, waiver count, wait time) and no personal data, comments or reasons.
- **FR-055**: All UI copy, state labels, reason chips, error messages and PDF labels MUST live in the Bahasa and English message files; the seller approval is mobile-first and the queue, review, audit viewer and settings are desktop-first, both on the Fluent 2 pure-flat design system without shadows, gradients, sparkle icons or emoji as icons.
- **FR-056**: Comments, reasons and revision notes MUST be stored as tenant business data, shown only to members of the tenant, and never sent to models, events, logs or telemetry.

### Key Entities

- **Approval Request**: id, run, result, brand, tier, policy snapshot (steps, sign-off required), submitter, run starter, state, round, eligible assets with frozen content hashes per round, excluded assets with reasons, `revisionOf`, decisions, comments, etag; one per campaign result.
- **Decision**: action, person, display name, role, time, round, from and to state, comment or reason chips and note, acknowledgements, confirmation or waiver ids touched.
- **Review Comment**: author, role, time, round, target (request, asset, or finding by rule id and fingerprint), text.
- **Waiver**: a 008 rule confirmation created by a Compliance member during review (status `countersigned`) with its reason; countersigns update existing 008 confirmations.
- **Workflow Policy**: tier data (steps, roles per action) plus the enterprise tenant setting for Marketing final sign-off; snapshotted into each request.
- **Revision Reason Catalog**: localized chip ids and labels, with optional mapping to 006 reason chips.
- **Asset Audit Record**: the sealed, self-contained record of one approved asset (FR-040), part of the audit chain.
- **Audit Entry (chained)**: every 001 audit entry extended with sequence number, previous hash, hash and `retainUntil`; special kinds `chain.genesis` and `chain.checkpoint`.
- **Chain Head**: per-tenant pointer to the latest sequence number and hash.
- **Notification**: recipient person, tenant, kind, request link, title key and parameters, created time, read time.
- **Demo Persona**: seeded demo person in the bank demo tenant with a single role, selectable only in demo sessions.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: A seller approves a result without open items in at most 2 taps and under 10 seconds from opening the result on a mid-range Android phone on 4G, and export unlocks immediately after.
- **SC-002**: A Compliance reviewer reaches a decision on a 3-asset request with the rule-by-rule report in under 10 minutes on average in a hallway test with 3 reviewers (persona target 10 to 20 minutes per set).
- **SC-003**: 100% of approved assets have a sealed asset audit record containing every FR-040 field, and 0 assets are approved or exportable without one.
- **SC-004**: 0 review decisions, countersigns or waivers are accepted from the submitter or run starter of a request, and 0 BLOCKER findings are waived, confirmed or ignored by gating, across the test suite.
- **SC-005**: 0 assets reach `approved` through any path other than a human decision (including the MCP save operation and direct service calls), verified by contract and integration tests.
- **SC-006**: Chain verification detects 100% of injected tampering cases (changed content, deleted entry, inserted entry, reordered entries) at the correct first position, and reports intact for untouched chains.
- **SC-007**: JSON audit exports are produced in under 5 seconds and PDF exports in under 10 seconds for a request of up to 8 assets, and 100% of JSON exports validate against the frozen schema.
- **SC-008**: Notifications appear to recipients within 10 seconds of the triggering decision in 95% of cases.
- **SC-009**: The cross-tenant suite passes with 0 leaks across requests, queue, notifications, audit records, exports and chain verification.
- **SC-010**: The approval queue and review report load in under 2 seconds for a tenant with 500 requests.
- **SC-011**: A judge completes the bank story (submit as Rina, approve as Sari, export PDF) in under 3 minutes using demo login.

## Assumptions

- Approval happens after the run has ended through separate api operations, not by pausing the workflow (doc 12 recommendation); the run event stream is not reopened and approval changes are not sent as run events.
- Reason chips for revise reuse the 006 chip ids where they map (`terlalu_ai`, `warna_norak`, `produknya_beda`, `kurang_lokal`, `terlalu_ramai`, `teks_tidak_natural`) plus revise-only chips (`harga_salah`, `teks_kurang_pas`, `ganti_gaya`, `lainnya`).
- Enterprise submitters are Marketing members; Designers can view results and comment through the run views of 006 and 009 but do not submit or decide. Admins manage the sign-off setting and see the audit viewer but only decide when they also hold the needed role.
- Working-day overdue markers use Monday to Friday in Asia/Jakarta without a holiday calendar.
- The PDF export is a readable rendering of the JSON export; the JSON export and the stored chain are the evidence of record.
- 008 already records owner and Marketing confirmations; this feature calls its confirmation and countersign operations instead of storing a second kind of record.
- Retention periods follow common Indonesian practice for company records (10 years) for banks and a shorter period for sellers; both are data and are unverified for legal sufficiency ("advice, not legal clearance").
- Library indexing of approved assets reuses the 003 verbalization and embedding pipeline at 0 credits, with usage recorded in the ledger.
- The hackathon runs one api replica (00-conventions), so per-tenant chain writes can be serialized in process with an optimistic check on the chain head.

## Out of Scope

- Brand health and operations dashboards, including approval lead time charts (013).
- MCP tools, including the `save_asset` tool itself (011); this feature only guarantees that saving never sets approved.
- Email, WhatsApp, Teams or push notifications; only in-app notifications.
- Revoking or recalling an approval after it is granted, and re-checking approved assets when a rules pack changes.
- Partial approval of some assets of a request while others stay in review.
- Anchoring chain checkpoints in write-once storage, a dedicated create-only data role for the audit store, and re-signing composed files with a C2PA certificate (pilot).
- Legal hold and regulator-facing portals; external auditors use exports.
- Publishing to social or marketplace platforms (JagaRupa never auto-publishes).
