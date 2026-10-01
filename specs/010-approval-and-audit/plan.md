# Implementation Plan: Human Approval and Audit Trail

**Branch**: `010-approval-and-audit` | **Date**: 2026-09-30 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `/specs/010-approval-and-audit/spec.md`

## Summary

Implement G8 human approval and the tamper-evident audit trail as two api slices. The `approval` slice implements the 006 `SaveApprovalHook` (one approval request per campaign result), a data-driven workflow engine whose states, actions and roles come from the frozen `approval_workflow.yaml` (single seller policy: there is no separate approve step; the owner's explicit 009 download, ZIP or share action is recorded as `approve_by_export` with its method, or she revises; no tier; user, 2026-09-30), eligibility and open-item computation over 009 composed assets, 007 final verdicts and 008 findings and confirmations, owner confirmations through the 008 confirmation service, revise with reason chips back to a prefilled Studio, the owner's in-app "Promo siap dicek" notification, the approved-asset marks that let 009 deliver files after the approval is recorded, and approved assets into the 003 library index. The `audit` slice replaces the 001 audit writer with a shared `AuditService` that appends every tenant entry to a per-tenant SHA-256 hash chain (RFC 8785 canonical JSON, gap-free sequence, chain head with etag, genesis for older entries), seals self-contained asset audit records at approval before the approval commits, verifies the chain (full or incremental), serves the audit viewer and the authoritative JSON export (PDF rendered in the browser with the existing jspdf) to the owner and, read-only and audited, to platform operators through the 013 operator area, stamps a fixed 5-year retention and ships an operator purge job that is dry run in `dev`. No model is called in the decision path; library indexing of approved assets reuses the 003 pipeline asynchronously. The enterprise multi-step workflow (Marketing submit, Compliance review, waivers, Marketing sign-off), separation of duties, the approval queue, bank demo personas and tiered retention were removed by the 2026-09-30 descope.

## Technical Context

**Language/Version**: Python 3.12 (uv) for the api; TypeScript 5 with Next.js 16 App Router and React 19 for web; JSON Schema 2020-12 and OpenAPI 3.1 for contracts; YAML 1.2 for workflow, revision reasons and audit configuration.

**Primary Dependencies**: Api: existing FastAPI, `pydantic` v2, `azure-cosmos`, `pyyaml`, `jsonschema`, `azure-monitor-opentelemetry`, stdlib `hashlib`, `zoneinfo`; new small dependency `rfc8785` (JSON Canonicalization Scheme for chain hashes). Web: existing `next-intl`, Radix/shadcn (`Dialog`, `Sheet`, `Tabs`, `Badge`, `Tooltip`, `Checkbox`, `Popover`), `components/ui/*`, `components/data/data-table-shell.tsx` and `pagination-bar.tsx`, `jspdf` and `jspdf-autotable` (already in `package.json`) via the `lib/export-utils.ts` pattern; no new web dependency.

**Storage**: Cosmos `jr/approvals` (HPK `/tenantId,/id`, provisioned by 002): `approval_request` (`ap-`), `notification` (`n-`). Cosmos `jr/audit` (001): chained `audit_entry` (extended with `seq`, `prevHash`, `hash`, `retainUntil`, `chainVersion`), `asset_audit_record` (`aar-`), `audit_chain_head` (`chain-head`). Additive fields: 006 `campaign_result.approval` (widened enum) and `approvalId`; 006 brief `revisionOf`; 009 `composed_asset.approved`, `approvalId`, `approvedAt`. 003 library entries of kind `approved_campaign` in `assets` and `assets-idx`. No Blob writes (exports are returned as JSON; PDFs are built in the browser).

**Testing**: PR (no Azure): pytest contract tests (workflow YAML equals the frozen JSON and exhaustive transition table, all 010 schemas and examples, merged 006 result and brief schemas keep earlier examples valid, audit entry patch covers every action used in code, OpenAPI snapshot diff, no schema combinators, i18n key parity, immutability lint on the audit container, RFC 8785 hash vectors and a chain tamper unit test on an in-memory repository), cross-tenant suite (approval, notifications, audit records, export, verify, operator operations refused for tenant sessions). Real Azure (`dev`): one live approval test on `t-umkm-busari` reusing one image run (`tests/live/test_approval_live.py`), the tamper drill on a disposable test tenant, Playwright happy path extended with approve and audit export (merge to `main` and manual only).

**Target Platform**: `ca-jr-api` (1 vCPU / 2 GiB, 1 replica, internal ingress) and `ca-jr-web` on Azure Container Apps (Indonesia Central); Cosmos `cosmos-jr-dev` (Indonesia Central). Mid-range Android Chrome and iOS Safari (seller approval, audit viewer), desktop Chromium and Edge (seller app on desktop, 013 operator area).

**Project Type**: Web application (Next.js at repo root, FastAPI in `services/api`).

**Performance Goals**: approval view under 1 s; decision under 1 s (approve with sealing of 8 records under 3 s); audit viewer list under 2 s for 500 requests; notification visibility under 10 s (5 s polling); JSON export under 5 s and browser PDF under 10 s for 8 assets; full chain verification of 10k entries under 5 s.

**Constraints**: browser never calls FastAPI (Server Actions only, no new Route Handler); tenant and person only from `TenantContext` (operator audit operations: tenant from the 013 operator tenant list behind the platform operations flag); no update or delete path on audit entries; no approved state without sealed records; states and transitions only from the frozen workflow file; no tier anywhere; reasons and notes never in events, logs, telemetry or notifications; single api replica (per-tenant chain lock in process); no mock mode; quota-safe CI.

**Scale/Scope**: hackathon: 1 demo tenant (`t-umkm-busari`) plus pilot testers; hundreds of requests and up to about 20k audit entries per tenant; 3 user stories (US1, US3, US6; US2, US4, US5, US7, US8 removed by descope), 41 active FRs (56 ids, 15 removed); screens: seller approval panel and revise sheet, seller audit list and record detail, notification bell (seller shell), operator audit page (013 operator area); 15 api operations (11 tenant, 4 operator); 0 new run event types; 3 configuration files.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| # | Principle | How this plan complies | Status |
|---|---|---|---|
| I | BFF Boundary and Thin Proxies | All approval, notification, audit and operator audit operations are Server Actions in `lib/actions/{approval,audit,notifications,ops-audit}/` via `internalFetch`; no new Route Handler; thin routers `services/api/app/api/v1/{approvals,audit,notifications,ops_audit}.py`; approval runs after the run, so no long work in a request; PDF rendered client side from JSON returned by a Server Action. | Pass |
| II | Tenancy From the Token | Tenant and person from `TenantContext` only; every doc in `/tenantId` partitions; other tenants' ids return `NOT_FOUND`; chain per tenant; notifications scoped to person and tenant; cross-tenant negative suite for requests, decisions, clearances, notifications, records, export and verify. The export includes the tenant id inside records, and operator operations take the tenant id from the 013 operator tenant list behind the platform operations flag (documented exceptions, see Complexity Tracking). | Pass |
| III | Rules as Data, Code Before Models | Workflow states, transitions, roles, the single policy, revision chips and retention are versioned YAML validated by frozen schemas; BLOCKER findings never clearable (008 enforcement reused plus eligibility exclusion); MAJOR needs the owner's recorded confirmation with reason; no tier field anywhere. | Pass |
| IV | Real Product Fidelity (Composite-Back) | No image processing here; the audit record preserves composite and lineage evidence (raw generation, cutouts, library assets, content hashes). | Pass |
| V | Brand Guardian Order: Code, Then Text, Then Vision | Human approval by the seller is required before export; `approved` is set only by a human decision; eligibility requires a final gate verdict and no BLOCKER; safety severity 2 needs an explicit acknowledgement. | Pass |
| VI | Exact Text Is Typeset, Never Generated | No rendering; approval freezes content hashes of the composed files whose text the Composer typeset, so approved bytes are exactly what was reviewed. | Pass |
| VII | Anti AI-Slop by Construction | Revise chips feed the 006 preset bandit; UI on Fluent 2 pure flat (data table shell, flat 1 px borders, no shadows, gradients, sparkle icons or emoji icons); Bahasa copy written natively in message files. | Pass |
| VIII | Channel Packs Are the Output Contract | Export stays governed by 009 channel packs; approval (recorded on the seller's explicit download, ZIP or share action) covers only eligible composed assets; the audit record cites catalog and pack group versions and the IPTC and C2PA provenance. | Pass |
| IX | Model and Cost Ceilings | No text, vision or image model in the decision path; library indexing of approved assets reuses the 003 verbalization (`chat` Luna xhigh) and embeddings at 0 credits with usage in the ledger; revision runs are charged by 006 admission as normal runs. | Pass |
| X | Observability and Auditability | Every final asset gets an immutable asset audit record (brief, library assets, rules and pack versions, models and engine versions, Guardian and Slop findings, loops, confirmations, approver, cost, C2PA/IPTC lineage, tenant) in a hash chain with verification; `jr.approval.*` and `jr.audit.*` spans with `jagarupa.*` attributes and a lead-time metric for 013. | Pass |
| XI | Security and Privacy (UU PDP) | Managed identity for Cosmos; no keys; audit personal data limited to person id, display name and role (no emails); notes and reasons stay in Indonesia Central, never in logs or telemetry; no data leaves Indonesia in this feature (003 indexing already disclosed); demo policy extended by an explicit allowlist, retention and purge stay refused; operator reads are audited in the tenant's own chain. | Pass |
| XII | Bahasa First, i18n From Day One | All copy, state labels, chips, errors, notification titles and PDF labels in `messages/{id,en}.json` from the first commit; seller approval and audit viewer mobile-first (2 taps to download or share, which approves), usable on desktop. | Pass |
| XIII | Frozen Contracts, Minimal Tests, Real Azure | Contracts frozen here: workflow state machine, request, decision, clearance, notification, revision reasons, asset audit record, export, verify, audit entry patch, result and brief patches, OpenAPI (flat, no combinators); PR contract and cross-tenant tests without Azure; live tests and e2e on `dev` reuse at most 1 image run. No SSE event schema change (approval is not a run event). No MCP tool in this feature (011); a contract assertion that `save_asset` has no approved field is queued for 011. | Pass |
| XIV | Writing Style: No Em Dashes | Specs, messages, PDF labels and commit messages checked by the em dash grep. | Pass |

Post-design re-check (after Phase 1): still Pass on all principles; deviations are listed in Complexity Tracking.

## Project Structure

### Documentation (this feature)

```text
specs/010-approval-and-audit/
├── plan.md              # This file
├── research.md          # Phase 0 decisions R1 to R21
├── data-model.md        # Request, decision, notification, chained entry, asset audit record, chain head, config
├── quickstart.md        # Validation guide
├── contracts/           # Frozen contracts (see contracts/README.md)
├── checklists/          # requirements, approval-audit-governance
└── tasks.md             # /speckit.tasks output
```

### Source Code (repository root)

```text
app/
├── (seller)/app/studio/runs/[id]/page.tsx               # + approval panel (approve-on-export note, Revisi), open items, revise sheet
├── (seller)/app/studio/page.tsx                         # + revision prefill (?revisionOf=ap-...)
├── (seller)/app/account/audit/page.tsx                  # owner audit list, chain status, verify
├── (seller)/app/account/audit/[recordId]/page.tsx      # record detail, export JSON / PDF
└── (ops)/ops/audit/page.tsx                             # 013 operator area: tenant pick, records, verify, export (read-only)

components/approval/                                     # approval-panel (seller), revise-sheet (chips + note),
                                                         # open-item-list, confirm-dialog, request-history,
                                                         # state-badge, excluded-assets
components/audit/                                        # record-list, record-detail sections, chain-status-badge,
                                                         # export-buttons (JSON download, PDF via export-utils)
components/layout/notification-bell.tsx                  # bell with unread count and list (seller shell)
lib/
├── actions/approval/                                    # getRunApproval, getApproval, decide, clear, getRevisionPrefill
├── actions/audit/                                       # listRecords, getRecord, exportAudit, verifyChain
├── actions/notifications/                               # getNotificationSummary, listNotifications, markRead
├── actions/ops-audit/                                   # listTenantRecords, getTenantRecord, exportTenantAudit, verifyTenantChain
├── audit/pdf.ts                                         # audit-export.v1 -> PDF with jspdf-autotable (i18n labels)
├── demo/demo.config.ts                                  # allowlist additions (research R14)
└── types/{approval,audit}.ts                            # generated from contracts
messages/{id,en}.json                                    # approval.*, audit.*, notifications.*, revision.chips.*,
                                                         # errors.APPROVAL_*, ops.audit.*

contracts/
├── approval/{approval-workflow.v1,approval-request.v1,approval-decision.request.v1,
│             approval-clearance.request.v1,notification.v1,revision-reasons.v1}.schema.json,
│             approval-state-machine.v1.json, examples/
├── audit/{asset-audit-record.v1,audit-export.v1,audit-record-summary.v1,audit-chain-verify.v1,audit-entry.v1}.schema.json, examples/
├── campaign/{campaign-result.v1,campaign-brief.v1}.schema.json   # additive patches
└── openapi/api.snapshot.json

services/api/
├── app/
│   ├── api/v1/approvals.py                              # run approval, get, decisions, clearances,
│   │                                                    # revision prefill, audit export (thin)
│   ├── api/v1/audit.py                                  # records list and get, chain verify (thin)
│   ├── api/v1/notifications.py                          # list, mark read (thin)
│   ├── api/v1/ops_audit.py                              # operator records, record, export, verify (thin, ops flag)
│   ├── approval/
│   │   ├── workflow.py                                  # load and validate approval_workflow.yaml, transition(), allowed_actions()
│   │   ├── models.py                                    # ApprovalRequest, Decision, OpenItem (pydantic)
│   │   ├── repository.py                                # approval_request docs, etag writes, queries
│   │   ├── hook_impl.py                                 # SaveApprovalHookImpl (006) registration
│   │   ├── eligibility.py                               # eligible and excluded assets, open items, hash freeze (R4)
│   │   ├── service.py                                   # decide, seal-then-commit, recovery (R9)
│   │   ├── clearances.py                                # owner confirm via 008 (R5)
│   │   ├── revision.py                                  # revise chips, 006 preference forward, prefill (R7)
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
├── scripts/{audit_genesis,audit_purge,audit_tamper_drill,seed_approvals}.py
└── tests/{contract,approval,audit,tenancy}/ + tests/live/test_approval_live.py

e2e/studio.spec.ts                                       # + first ZIP download approves as owner (method zip), audit export
.agent/docs/{architecture,backend,authentication}.md     # approval and audit slices, demo allowlist, operator audit access
docs/architecture/overall-flow.md                        # approval state diagram reference (no change to flows)
```

**Structure Decision**: Follow the 001 to 009 vertical slices: `approval` (workflow engine, hook implementation, decisions, owner confirmations, notifications, approved assets) and `audit` (chained writer, record builder, verification, export, retention) in the api, registered at startup through the 006 hook registry; the 001 audit writer delegates to `audit.service` so every feature's entries are chained without changing their call sites. Server Actions in `lib/actions/{approval,audit,notifications,ops-audit}`, UI in `components/approval`, `components/audit` and the notification bell, pages in the seller app and the 013 operator area. Additive changes only to earlier features: 006 result and brief fields and admission check, 009 composed asset marks, 003 approved library entries, 001 demo allowlist, 013 operator flag reuse. No Bicep change.

## Complexity Tracking

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| Audit export response contains the tenant id (exception to "no tenant ids in responses") | External auditors need the tenant identity inside the evidence, and the chain hashes cover the stored record including `tenantId` so a third party can recompute them | Omitting it breaks hash recomputation outside JagaRupa; a display name alone is not a stable identifier |
| Per-tenant chain serialized by an in-process lock plus an etag on the chain head | Cosmos cannot batch across logical partitions (HPK `/tenantId,/id` makes every doc its own partition); the api runs as a single replica by convention | A second store or Azure Confidential Ledger adds a service, region and cost; a transactional per-tenant container would need a 002 partition redesign |
| Audit export is a GET with a side effect (`audit.exported` entry) | Same pattern as 009 exports; keeps exports simple for demo sessions | A POST export adds an allowlist entry and a second call for the same data |
| Demo sessions may perform seller decisions and approval-time confirmations (widening the 001 allowlist and superseding the 008 demo refusal for approval-time confirmations) | The judge storyline requires "Bu Sari approves, audit export" | Keeping demo read-only removes the approval demo |
| Operator audit operations take a tenant id in the path (exception to "tenant only from the token") | MII ops must support sellers with read-only audit records, verification and exports, as kept by the descope | Impersonating the tenant session hides the access; the operator flag from the verified session (013 allowlist) authorizes it and every call is written to the tenant's own chain (`audit.ops_accessed`) |
