# Implementation Plan: Human Approval and Audit Trail

**Branch**: `010-approval-and-audit` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/010-approval-and-audit/spec.md`

## Summary

Implement G8 human approval and the tamper-evident audit trail as two api slices. The `approval` slice implements the 006 `SaveApprovalHook` (one approval request per campaign result), a data-driven workflow engine whose states, actions, roles and separation-of-duties flags come from the frozen `approval_workflow.yaml` (UMKM seller decision; enterprise Marketing submit, Compliance review, optional Marketing sign-off via a tenant setting), eligibility and open-item computation over 009 composed assets, 007 final verdicts and 008 findings and confirmations, clearances (owner confirm, Compliance waive and countersign) through the 008 confirmation service, the rule-by-rule review report, revise with reason chips back to a prefilled Studio, in-app notifications and the approval queue, the approved-asset marks that unlock 009 exports, and approved assets into the 003 library index. The `audit` slice replaces the 001 audit writer with a shared `AuditService` that appends every tenant entry to a per-tenant SHA-256 hash chain (RFC 8785 canonical JSON, gap-free sequence, chain head with etag, genesis for older entries), seals self-contained asset audit records at approval before the approval commits, verifies the chain (full or incremental), serves the audit viewer and the authoritative JSON export (PDF rendered in the browser with the existing jspdf), stamps retention from tier data and ships an operator purge job that is dry run in `dev`. Demo sessions get two bank personas so separation of duties works in the judge storyline. No model is called in the decision path; library indexing of approved assets reuses the 003 pipeline asynchronously.

## Technical Context

**Language/Version**: Python 3.12 (uv) for the api; TypeScript 5 with Next.js 16 App Router and React 19 for web; JSON Schema 2020-12 and OpenAPI 3.1 for contracts; YAML 1.2 for workflow, revision reasons and audit configuration.

**Primary Dependencies**: Api: existing FastAPI, `pydantic` v2, `azure-cosmos`, `pyyaml`, `jsonschema`, `azure-monitor-opentelemetry`, stdlib `hashlib`, `zoneinfo`; new small dependency `rfc8785` (JSON Canonicalization Scheme for chain hashes). Web: existing `next-intl`, Radix/shadcn (`Dialog`, `Sheet`, `Tabs`, `Badge`, `Tooltip`, `Checkbox`, `Popover`), `components/ui/*`, `components/data/data-table-shell.tsx` and `pagination-bar.tsx`, `jspdf` and `jspdf-autotable` (already in `package.json`) via the `lib/export-utils.ts` pattern; no new web dependency.

**Storage**: Cosmos `jr/approvals` (HPK `/tenantId,/id`, provisioned by 002): `approval_request` (`ap-`), `notification` (`n-`). Cosmos `jr/audit` (001): chained `audit_entry` (extended with `seq`, `prevHash`, `hash`, `retainUntil`, `chainVersion`), `asset_audit_record` (`aar-`), `audit_chain_head` (`chain-head`). Additive fields: 006 `campaign_result.approval` (widened enum) and `approvalId`; 006 brief `revisionOf`; 009 `composed_asset.approved`, `approvalId`, `approvedAt`; 001 tenant settings `approval.requireMarketingSignoff`. 003 library entries of kind `approved_campaign` in `assets` and `assets-idx`. No Blob writes (exports are returned as JSON; PDFs are built in the browser).

**Testing**: PR (no Azure): pytest contract tests (workflow YAML equals the frozen JSON and exhaustive transition table, all 010 schemas and examples, merged 006 result and brief schemas keep earlier examples valid, audit entry patch covers every action used in code, OpenAPI snapshot diff, no schema combinators, i18n key parity, immutability lint on the audit container, RFC 8785 hash vectors and a chain tamper unit test on an in-memory repository), cross-tenant suite (approval, queue, notifications, audit records, export, verify). Real Azure (`dev`): one live approval test per tier reusing one image run (`tests/live/test_approval_live.py`), the tamper drill on a disposable test tenant, Playwright happy path extended with approve and audit export (merge to `main` and manual only).

**Target Platform**: `ca-jr-api` (1 vCPU / 2 GiB, 1 replica, internal ingress) and `ca-jr-web` on Azure Container Apps (Indonesia Central); Cosmos `cosmos-jr-dev` (Indonesia Central). Mid-range Android Chrome and iOS Safari (seller approval), desktop Chromium and Edge (console queue, review, audit viewer).

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`).

**Performance Goals**: approval view under 1 s; review report under 2 s for 8 assets; decision under 1 s (approve with sealing of 8 records under 3 s); queue under 2 s for 500 requests; notification visibility under 10 s (5 s polling); JSON export under 5 s and browser PDF under 10 s for 8 assets; full chain verification of 10k entries under 5 s.

**Constraints**: browser never calls FastAPI (Server Actions only, no new Route Handler); tenant and person only from `TenantContext`; no update or delete path on audit entries; no approved state without sealed records; states and transitions only from the frozen workflow file; no tier branches outside workflow data (lint); comments, reasons and notes never in events, logs, telemetry or notifications; single api replica (per-tenant chain lock in process); no mock mode; quota-safe CI.

**Scale/Scope**: hackathon: 2 demo tenants plus pilot testers; hundreds of requests and up to about 20k audit entries per tenant; 8 user stories, 56 FRs; screens: seller approval panel and revise sheet, seller audit list, console queue, review page, audit viewer list and detail, sign-off setting, notification bell (both shells), demo persona switch; 16 api operations; 0 new run event types; 3 configuration files.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | All approval, queue, notification, audit and persona operations are Server Actions in `lib/actions/{approval,audit,notifications}/` via `internalFetch`; no new Route Handler; thin routers `services/api/app/api/v1/{approvals,audit,notifications,demo_persona}.py`; approval runs after the run, so no long work in a request; PDF rendered client side from JSON returned by a Server Action. | Pass |
| II | Tenancy From the Token | Tenant and person from `TenantContext` only; every doc in `/tenantId` partitions; other tenants' ids return `NOT_FOUND`; chain per tenant; notifications scoped to person and tenant; cross-tenant negative suite for requests, queue, decisions, clearances, comments, notifications, records, export and verify. The export includes the caller's own tenant id inside records (documented contract exception, value from the session). | Pass |
| III | Rules as Data, Code Before Models | Workflow states, transitions, roles, separation-of-duties flags, tier policies, revision chips, retention and overdue rules are versioned YAML validated by frozen schemas; BLOCKER findings never clearable (008 enforcement reused plus eligibility exclusion); MAJOR needs a recorded confirmation or Compliance waiver with reason; no tier branch in `app/approval` or `app/audit` (lint). | Pass |
| IV | Real Product Fidelity (Composite-Back) | No image processing here; the audit record preserves composite and lineage evidence (raw generation, cutouts, library assets, content hashes). | Pass |
| V | Brand Guardian Order: Code, Then Text, Then Vision | Human approval (seller, or Marketing plus Compliance) is required before export; `approved` is set only by a human decision; eligibility requires a final gate verdict and no BLOCKER; safety severity 2 needs an explicit acknowledgement; `REG-HITL-01` and `REG-AUD-01` reported satisfied only after approval with sealed records. | Pass |
| VI | Exact Text Is Typeset, Never Generated | No rendering; approval freezes content hashes of the composed files whose text the Composer typeset, so approved bytes are exactly what was reviewed. | Pass |
| VII | Anti AI-Slop by Construction | Revise chips feed the 006 preset bandit; UI on Fluent 2 pure flat (data table shell, stat cards for queue counts, flat 1 px borders, no shadows, gradients, sparkle icons or emoji icons); Bahasa copy written natively in message files. | Pass |
| VIII | Channel Packs Are the Output Contract | Export stays governed by 009 channel packs; approval only unlocks eligible composed assets; the audit record cites catalog and pack group versions and the IPTC and C2PA provenance. | Pass |
| IX | Model and Cost Ceilings | No text, vision or image model in the decision path; library indexing of approved assets reuses the 003 verbalization (`chat` Luna xhigh) and embeddings at 0 credits with usage in the ledger; revision runs are charged by 006 admission as normal runs. | Pass |
| X | Observability and Auditability | Every final asset gets an immutable asset audit record (brief, library assets, rules and pack versions, models and engine versions, Guardian and Slop findings, loops, confirmations and waivers, approvers, cost, C2PA/IPTC lineage, tenant) in a hash chain with verification; `jr.approval.*` and `jr.audit.*` spans with `jagarupa.*` attributes and a lead-time metric for 013. | Pass |
| XI | Security and Privacy (UU PDP) | Managed identity for Cosmos; no keys; audit personal data limited to person id, display name and role (no emails); comments and reasons stay in Indonesia Central, never in logs or telemetry; no data leaves Indonesia in this feature (003 indexing already disclosed); demo personas are fictional; demo policy extended by an explicit allowlist, settings and retention stay refused. | Pass |
| XII | Bahasa First, i18n From Day One | All copy, state labels, chips, errors, notification titles and PDF labels in `messages/{id,en}.json` from the first commit; seller approval mobile-first (2 taps), console desktop-first. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Contracts frozen here: workflow state machine, request, review, decision, clearance, comment, notification, revision reasons, asset audit record, export, verify, audit entry patch, result and brief patches, OpenAPI (flat, no combinators); PR contract and cross-tenant tests without Azure; live tests and e2e on `dev` reuse at most 1 image run. No SSE event schema change (approval is not a run event). No MCP tool in this feature (011); a contract assertion that `save_asset` has no approved field is queued for 011. | Pass |
| XIV | Writing Style: No Em Dashes | Specs, messages, PDF labels and commit messages checked by the em dash grep. | Pass |

Post-design re-check (after Phase 1): still Pass on all principles; deviations are listed in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/010-approval-and-audit/
├── plan.md              # This file
├── research.md          # Phase 0 decisions R1 to R21
├── data-model.md        # Request, decision, comment, notification, chained entry, asset audit record, chain head, config
├── quickstart.md        # Validation guide
├── contracts/           # Frozen contracts (see contracts/README.md)
├── checklists/          # requirements, approval-audit-governance
└── tasks.md             # /speckit.tasks output
```

### Source Code (repository root)

```text
app/
├── (seller)/app/studio/runs/[id]/page.tsx               # + approval panel (Setujui / Revisi), open items, revise sheet
├── (seller)/app/studio/page.tsx                         # + revision prefill (?revisionOf=ap-...)
├── (seller)/app/account/audit/page.tsx                  # owner audit list, record detail sheet, export
├── (console)/console/approvals/page.tsx                 # approval queue
├── (console)/console/approvals/[id]/page.tsx            # review page: rule-by-rule report, clearances, decisions
├── (console)/console/audit/page.tsx                     # audit viewer list, chain status, verify
├── (console)/console/audit/[recordId]/page.tsx          # record detail, export JSON / PDF
├── (console)/console/studio/page.tsx                    # + revision prefill
└── (console)/console/settings/page.tsx                  # + "Wajib tanda tangan akhir Marketing" (Admin)

components/approval/                                     # approval-panel (seller), revise-sheet (chips + note),
                                                         # open-item-list, clearance-dialog (confirm, waive, countersign),
                                                         # decision-bar (approve, send back, reject, sign off, resubmit),
                                                         # review-report (asset tabs, verdict summary, gate list,
                                                         # finding table with evidence overlay reuse from 007),
                                                         # request-history, comment-thread, queue-table, state-badge,
                                                         # sod-notice, excluded-assets
components/audit/                                        # record-list, record-detail sections, chain-status-badge,
                                                         # export-buttons (JSON download, PDF via export-utils)
components/layout/notification-bell.tsx                  # bell with unread count and list (both shells)
components/layout/demo-persona-switch.tsx                # account menu entry (demo, bank tenant only)
lib/
├── actions/approval/                                    # getRunApproval, getApproval, getReview, submit, decide, clear,
│                                                        # comment, listApprovals, getRevisionPrefill
├── actions/audit/                                       # listRecords, getRecord, exportAudit, verifyChain
├── actions/notifications/                               # getNotificationSummary, listNotifications, markRead
├── actions/auth/demo-persona.ts                         # switchDemoPersona (reissues session like tenant switch)
├── audit/pdf.ts                                         # audit-export.v1 -> PDF with jspdf-autotable (i18n labels)
├── demo/demo.config.ts                                  # allowlist additions (research R14)
└── types/{approval,audit}.ts                            # generated from contracts
messages/{id,en}.json                                    # approval.*, audit.*, notifications.*, revision.chips.*,
                                                         # errors.APPROVAL_*, errors.DEMO_PERSONA_*

contracts/
├── approval/{approval-workflow.v1,approval-request.v1,approval-review.v1,approval-submit.request.v1,
│             approval-decision.request.v1,approval-clearance.request.v1,approval-comment.request.v1,
│             notification.v1,revision-reasons.v1}.schema.json, approval-state-machine.v1.json, examples/
├── audit/{asset-audit-record.v1,audit-export.v1,audit-record-summary.v1,audit-chain-verify.v1,audit-entry.v1}.schema.json, examples/
├── campaign/{campaign-result.v1,campaign-brief.v1}.schema.json   # additive patches
└── openapi/api.snapshot.json

services/api/
├── app/
│   ├── api/v1/approvals.py                              # run approval, submit, queue, get, review, decisions,
│   │                                                    # clearances, comments, revision prefill, audit export (thin)
│   ├── api/v1/audit.py                                  # records list and get, chain verify (thin)
│   ├── api/v1/notifications.py                          # list, mark read (thin)
│   ├── api/v1/demo_persona.py                           # persona switch (thin)
│   ├── approval/
│   │   ├── workflow.py                                  # load and validate approval_workflow.yaml, transition(), allowed_actions()
│   │   ├── models.py                                    # ApprovalRequest, Decision, Comment, OpenItem (pydantic)
│   │   ├── repository.py                                # approval_request docs, etag writes, queries
│   │   ├── hook_impl.py                                 # SaveApprovalHookImpl (006) registration
│   │   ├── eligibility.py                               # eligible and excluded assets, open items, hash freeze (R4)
│   │   ├── service.py                                   # submit, decide, SoD, seal-then-commit, recovery (R6, R9)
│   │   ├── clearances.py                                # confirm, waive, countersign via 008 (R5)
│   │   ├── review.py                                    # rule-by-rule report aggregation (007, 008)
│   │   ├── revision.py                                  # revise chips, 006 preference forward, prefill (R7)
│   │   ├── queue.py                                     # queue query, working days, overdue (R13, R18)
│   │   ├── notifications.py                             # create, list, mark read (R12)
│   │   ├── approved_assets.py                           # composed_asset marks, result mirror, library.add_approved (R15)
│   │   └── telemetry.py                                 # jr.approval.* spans and lead-time metric (R20)
│   ├── audit/
│   │   ├── service.py                                   # AuditService.append (chain, lock, head etag, recovery) (R8)
│   │   ├── canonical.py                                 # RFC 8785 canonical form and entry hash
│   │   ├── repository.py                                # create-only audit docs, chain head replace, ordered scans (R17)
│   │   ├── record_builder.py                            # asset audit record from 003, 005 to 009 sources (R9)
│   │   ├── verify.py                                    # full and incremental verification (R11)
│   │   ├── export.py                                    # audit-export.v1 builder (R10)
│   │   ├── retention.py                                 # retainUntil from audit.yaml (R16)
│   │   └── telemetry.py                                 # jr.audit.* spans
│   ├── tenancy/audit.py                                 # 001 writer now delegates to audit.service (additive)
│   ├── campaign/hooks/save_approval.py                  # 006 protocol unchanged; default replaced at startup
│   ├── campaign/admission.py                            # + revisionOf validation (additive)
│   ├── composer/repository.py                           # + approved marks (009, additive)
│   ├── composer/export.py                               # ExportGate also requires composed_asset.approved (009, additive)
│   ├── library/approved.py                              # 003 add_approved (kind approved_campaign)
│   └── core/errors.py                                   # + 010 error codes
├── config/{approval_workflow,revision_reasons,audit}.yaml
├── scripts/{audit_genesis,audit_purge,audit_tamper_drill,seed_approvals}.py, seed_demo.py (+ personas)
└── tests/{contract,approval,audit,tenancy}/ + tests/live/test_approval_live.py

e2e/studio.spec.ts                                       # + approve as owner, listing pack unlocked, audit export
.agent/docs/{architecture,backend,authentication}.md     # approval and audit slices, demo personas
docs/architecture/overall-flow.md                        # approval state diagram reference (no change to flows)
```

**Structure Decision**: Follow the 001 to 009 vertical slices: `approval` (workflow engine, hook implementation, decisions, clearances, review, notifications, queue, approved assets) and `audit` (chained writer, record builder, verification, export, retention) in the api, registered at startup through the 006 hook registry; the 001 audit writer delegates to `audit.service` so every feature's entries are chained without changing their call sites. Server Actions in `lib/actions/{approval,audit,notifications}`, UI in `components/approval`, `components/audit` and two shell components, pages under both surfaces. Additive changes only to earlier features: 006 result and brief fields and admission check, 009 composed asset marks, 003 approved library entries, 001 settings field, demo personas and allowlist. No Bicep change.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Audit export response contains the caller's own tenant id (exception to "no tenant ids in responses") | External auditors need the tenant identity inside the evidence, and the chain hashes cover the stored record including `tenantId` so a third party can recompute them | Omitting it breaks hash recomputation outside JagaRupa; a display name alone is not a stable identifier |
| Per-tenant chain serialized by an in-process lock plus an etag on the chain head | Cosmos cannot batch across logical partitions (HPK `/tenantId,/id` makes every doc its own partition); the api runs as a single replica by convention | A second store or Azure Confidential Ledger adds a service, region and cost; a transactional per-tenant container would need a 002 partition redesign |
| Audit export is a GET with a side effect (`audit.exported` entry) | Same pattern as 009 exports; keeps exports simple for demo sessions | A POST export adds an allowlist entry and a second call for the same data |
| Demo sessions may perform approval decisions and review-time clearances (widening the 001 allowlist and superseding the 008 demo refusal for approval-time confirmations) | The judge storyline requires "Sari approves" and separation of duties must be shown live | Keeping demo read-only removes the core enterprise demo; exempting demo from separation of duties hides the control |
