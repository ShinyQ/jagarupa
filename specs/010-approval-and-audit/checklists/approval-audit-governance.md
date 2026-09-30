# Approval Governance, Audit Integrity, Tenancy and Seller UX Requirements Checklist: Human Approval and Audit Trail

**Purpose**: Unit tests for the requirements text of the seller-confirm workflow, the export gate, the immutable audit record and hash chain, retention, tenancy and demo policy, and the seller approval UX (reviewer gate before implementation)
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

Chosen focus (autonomous, no user input; UMKM only after the 2026-09-30 descope): workflow and frozen state machine (constitution III, V), owner confirmations (III), export gate and approved flag ownership (V, VIII), audit record completeness, immutability, tamper evidence and retention (X), tenancy, operator access, personal data and demo policy (II, XI), plus seller UX with i18n (XII); depth: formal release gate; audience: PR reviewers and implementers of 010 and consumers in 009, 011 and 013. Assumptions: MCP (011) and dashboards (013) are judged only as interfaces; the retention period is research, judged for completeness and traceability, not for legal sufficiency.

## Requirement Completeness

- [ ] CHK001 Are all approval states, terminal states and every allowed transition with its actor role listed in one place? [Completeness, Spec §FR-002, §FR-003, contracts/approval-state-machine.v1.json]
- [ ] CHK002 Are the requirements for creating a request specified for every run outcome (passed, needs_review, partial, failed, cancelled, replay)? [Completeness, Spec §FR-001, Edge Cases]
- [ ] CHK003 Is every kind of open item enumerated, including run-level copy findings not tied to one asset? [Completeness, Spec §FR-010, Data Model §1]
- [ ] CHK004 Are all FR-040 audit record sections traceable to a source feature record (003, 005, 006, 007, 008, 009, usage ledger)? [Completeness, Spec §FR-040, Research R9]
- [ ] CHK005 Is the notification trigger and recipient (result ready, owner) defined? [Completeness, Spec §FR-033]
- [ ] CHK006 Are audit entry actions listed for every decision, clearance, seal, export, verification and operator access? [Completeness, Data Model §6, contracts/audit-entry.v1.patch.json]
- [ ] CHK007 Are requirements defined for what happens to approved assets in the library and index, including indexing failure? [Completeness, Spec §FR-031, Edge Cases]
- [ ] CHK008 Is the Studio revision prefill content (brief, chips, note) specified? [Completeness, Spec §FR-014, contracts/openapi.approval.yaml]

## Requirement Clarity

- [ ] CHK009 Is "eligible asset" defined with measurable conditions (status, final verdict present, no BLOCKER in the latest final verdict)? [Clarity, Spec §FR-008]
- [ ] CHK011 Are note and reason length limits stated for each action? [Clarity, Spec §FR-003, §FR-013, §FR-014]
- [ ] CHK013 Is the hash input (canonical form, excluded storage fields) specified so an external auditor can recompute it? [Clarity, Data Model §6, Research R8]

Removed by descope (2026-09-30): CHK010, CHK012, CHK014.

## Requirement Consistency

- [ ] CHK015 Are the approval enum values in the 006 result patch consistent with the 009 export gate mapping (`not_applicable` vs `not_available`)? [Consistency, contracts/campaign-result.v1.patch.json, Data Model §10]
- [ ] CHK016 Is the demo allowlist extension consistent with 001 FR-009 and explicitly reconciled with the 008 demo refusal of standalone confirmations? [Consistency, Spec §FR-053, Plan Complexity Tracking]
- [ ] CHK019 Is the "no tenant id" rule consistent with the audit export and operator operation exceptions, and are both justified? [Consistency, contracts/README.md, Plan Complexity Tracking]

Removed by descope (2026-09-30): CHK017, CHK018.

## Acceptance Criteria Quality

- [ ] CHK020 Can SC-004 (0 BLOCKER confirmations) be measured from test evidence without manual judgment? [Measurability, Spec §SC-004]
- [ ] CHK021 Is SC-006 defined over an explicit set of tamper cases with expected first-break positions? [Measurability, Spec §SC-006, §FR-047]
- [ ] CHK022 Are timing targets (SC-001, SC-007, SC-008, SC-010) stated with the conditions under which they are measured? [Measurability, Spec §SC-001, §SC-007, §SC-008, §SC-010]

## Scenario Coverage

- [ ] CHK023 Are concurrent decisions on the same request addressed? [Coverage, Spec §FR-007, Edge Cases]
- [ ] CHK024 Are requirements defined for assets that change after the approval view was loaded? [Coverage, Spec §FR-009, Edge Cases]
- [ ] CHK026 Is the revision chain (revision of a revision, supersede when the revision's request is created) specified? [Coverage, Spec §FR-022, Edge Cases]
- [ ] CHK027 Are recovery requirements defined when the process stops between sealing and committing an approval? [Coverage, Recovery, Spec §FR-037, Research R9]

Removed by descope (2026-09-30): CHK025.

## Edge Case Coverage

- [ ] CHK029 Is behavior defined when every asset is excluded? [Edge Case, Edge Cases]
- [ ] CHK030 Is behavior defined for library assets or files deleted after approval? [Edge Case, Spec §US3 scenario 4, §FR-039]
- [ ] CHK031 Is behavior defined when a newer rules pack version appears after the run? [Edge Case, Edge Cases, Out of Scope]

Removed by descope (2026-09-30): CHK028.

## Security, Privacy and Tenancy

- [ ] CHK032 Is every read and mutation required to verify tenant ownership with not-found semantics for other tenants? [Security, Spec §FR-050]
- [ ] CHK033 Does the cross-tenant suite requirement enumerate every surface (requests, decisions, clearances, notifications, records, export, verify, operator operations)? [Coverage, Spec §FR-051]
- [ ] CHK034 Is personal data in audit records and exports minimized and justified (id, display name, role; no emails)? [Privacy, Spec §FR-041]
- [ ] CHK035 Are reasons and notes excluded from events, logs, telemetry and notifications? [Privacy, Spec §FR-034, §FR-056]
- [ ] CHK036 Is the rule that only a human decision sets approved stated for every write path including the future MCP save operation? [Security, Spec §FR-032, contracts/README.md]
- [ ] CHK037 Is the absence of any update or delete path for audit entries stated as a requirement and backed by a verification method? [Security, Spec §FR-038, Research R17]
- [ ] CHK038 Is operator audit access constrained (013 allowlist flag, read-only, audited in the tenant chain, unreachable from tenant sessions)? [Security, Spec §FR-042, §FR-050, §FR-051]

## Compliance and Retention

- [ ] CHK040 Is the retention period (5 years, data) and who can change it specified? [Completeness, Spec §FR-048, Clarifications]
- [ ] CHK041 Is the purge process specified including dry-run in `dev` and chain continuity after removal? [Completeness, Spec §FR-049]
- [ ] CHK042 Is the advice label requirement for unverified rules carried into the approval screens? [Consistency, Spec §US1 scenario 2, §FR-012]

Removed by descope (2026-09-30): CHK039.

## UX and i18n

- [ ] CHK043 Is the seller approve path bounded in taps and are disabled states explained in plain Bahasa? [Clarity, Spec §FR-012, §SC-001]
- [ ] CHK045 Are all new strings (states, chips, errors, notification titles, PDF labels) required in both message files? [Completeness, Spec §FR-055]
- [ ] CHK046 Are Fluent 2 pure-flat constraints stated for the approval panel, audit viewer and bell? [Consistency, Spec §FR-055]

Removed by descope (2026-09-30): CHK044.

## Dependencies and Assumptions

- [ ] CHK047 Are the interfaces consumed from 006 to 009 named with the exact fields used? [Dependency, Data Model §10, contracts/README.md]
- [ ] CHK048 Is the single-replica assumption behind chain serialization documented with its failure mode? [Assumption, Spec §Assumptions, Research R8]
