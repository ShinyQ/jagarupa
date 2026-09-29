# Approval Governance, Audit Integrity, Tenancy and Review UX Requirements Checklist: Human Approval and Audit Trail

**Purpose**: Unit tests for the requirements text of the approval workflow, separation of duties, waivers, the export gate, the immutable audit record and hash chain, retention, tenancy and demo policy, and the seller and Compliance review UX (reviewer gate before implementation)
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

Chosen focus (autonomous, no user input): workflow and frozen state machine (constitution III, V), separation of duties and waivers (III, doc 04 Q3), export gate and approved flag ownership (V, VIII), audit record completeness, immutability, tamper evidence and retention (X, POJK 22/2023 Ps.32(3)), tenancy, personal data and demo policy (II, XI), plus seller and Compliance UX with i18n (XII); depth: formal release gate; audience: PR reviewers and implementers of 010 and consumers in 009, 011 and 013. Assumptions: MCP (011) and dashboards (013) are judged only as interfaces; retention periods and waiver wording are research, judged for completeness and traceability, not for legal sufficiency.

## Requirement Completeness

- [ ] CHK001 Are all approval states, terminal states and every allowed transition with its actor role and tier listed in one place? [Completeness, Spec §FR-002, §FR-003, contracts/approval-state-machine.v1.json]
- [ ] CHK002 Are the requirements for creating a request specified for every run outcome (passed, needs_review, partial, failed, cancelled, replay)? [Completeness, Spec §FR-001, Edge Cases]
- [ ] CHK003 Is every kind of open item enumerated, including run-level copy findings not tied to one asset? [Completeness, Spec §FR-010, Data Model §1]
- [ ] CHK004 Are all FR-040 audit record sections traceable to a source feature record (003, 005, 006, 007, 008, 009, usage ledger)? [Completeness, Spec §FR-040, Research R9]
- [ ] CHK005 Are notification triggers and recipients defined for every state change, including no available reviewer? [Completeness, Spec §FR-033]
- [ ] CHK006 Are audit entry actions listed for every decision, clearance, refusal, seal, export, verification and persona switch? [Completeness, Data Model §6, contracts/audit-entry.v1.patch.json]
- [ ] CHK007 Are requirements defined for what happens to approved assets in the library and index, including indexing failure? [Completeness, Spec §FR-031, Edge Cases]
- [ ] CHK008 Is the Studio revision prefill content (brief, chips, note, send-back comments) specified for both tiers? [Completeness, Spec §FR-014, §FR-021, contracts/openapi.approval.yaml]

## Requirement Clarity

- [ ] CHK009 Is "eligible asset" defined with measurable conditions (status, final verdict present, no BLOCKER in the latest final verdict)? [Clarity, Spec §FR-008]
- [ ] CHK010 Is "own asset" for separation of duties defined precisely (any-round submitter or run starter), and is its scope limited to enterprise review actions? [Clarity, Spec §FR-018, Clarifications]
- [ ] CHK011 Are comment and reason length limits stated for each action? [Clarity, Spec §FR-020, §FR-021, §FR-014]
- [ ] CHK012 Is "overdue" quantified with a calendar and time zone? [Clarity, Spec §FR-035, Assumptions]
- [ ] CHK013 Is the hash input (canonical form, excluded storage fields) specified so an external auditor can recompute it? [Clarity, Data Model §6, Research R8]
- [ ] CHK014 Is "waiver" distinguished from "confirmation" and "countersign" with one canonical record type? [Clarity, Spec §Terms, §FR-025]

## Requirement Consistency

- [ ] CHK015 Are the approval enum values in the 006 result patch consistent with the 009 export gate mapping (`not_applicable` vs `not_available`)? [Consistency, contracts/campaign-result.v1.patch.json, Data Model §10]
- [ ] CHK016 Is the demo allowlist extension consistent with 001 FR-009 and explicitly reconciled with the 008 demo refusal of standalone confirmations? [Consistency, Spec §FR-053, Plan Complexity Tracking]
- [ ] CHK017 Is the 008 countersign rule (Compliance only, enterprise only) consistent with the 010 clearance rules and separation of duties? [Consistency, Spec §FR-025, §FR-018]
- [ ] CHK018 Do the user story acceptance scenarios and FR-030 agree that `awaiting_signoff` keeps export locked? [Consistency, Spec §US7, §FR-030]
- [ ] CHK019 Is the "no tenant id in responses" rule consistent with the audit export exception and is the exception justified? [Consistency, contracts/README.md, Plan Complexity Tracking]

## Acceptance Criteria Quality

- [ ] CHK020 Can SC-004 (0 self-reviews, 0 BLOCKER waivers) be measured from test evidence without manual judgment? [Measurability, Spec §SC-004]
- [ ] CHK021 Is SC-006 defined over an explicit set of tamper cases with expected first-break positions? [Measurability, Spec §SC-006, §FR-047]
- [ ] CHK022 Are timing targets (SC-001, SC-007, SC-008, SC-010) stated with the conditions under which they are measured? [Measurability, Spec §SC-001, §SC-007, §SC-008, §SC-010]

## Scenario Coverage

- [ ] CHK023 Are concurrent decisions on the same request addressed? [Coverage, Spec §FR-007, Edge Cases]
- [ ] CHK024 Are requirements defined for assets that change after submission? [Coverage, Spec §FR-009, Edge Cases]
- [ ] CHK025 Are membership changes during review (role removed, member removed) addressed? [Coverage, Edge Cases]
- [ ] CHK026 Is the revision chain (revision of a revision, supersede on submit) specified for both tiers? [Coverage, Spec §FR-022, Edge Cases]
- [ ] CHK027 Are recovery requirements defined when the process stops between sealing and committing an approval? [Coverage, Recovery, Spec §FR-037, Research R9]

## Edge Case Coverage

- [ ] CHK028 Is behavior defined when the only Compliance member is the submitter? [Edge Case, Spec §FR-019]
- [ ] CHK029 Is behavior defined when every asset is excluded? [Edge Case, Edge Cases]
- [ ] CHK030 Is behavior defined for library assets or files deleted after approval? [Edge Case, Spec §US3 scenario 4, §FR-039]
- [ ] CHK031 Is behavior defined when a newer rules pack version appears after submission? [Edge Case, Edge Cases, Out of Scope]

## Security, Privacy and Tenancy

- [ ] CHK032 Is every read and mutation required to verify tenant ownership with not-found semantics for other tenants? [Security, Spec §FR-050]
- [ ] CHK033 Does the cross-tenant suite requirement enumerate every surface (requests, queue, decisions, clearances, comments, notifications, records, export, verify)? [Coverage, Spec §FR-051]
- [ ] CHK034 Is personal data in audit records and exports minimized and justified (id, display name, role; no emails)? [Privacy, Spec §FR-041]
- [ ] CHK035 Are comments, reasons and notes excluded from events, logs, telemetry and notifications? [Privacy, Spec §FR-034, §FR-056]
- [ ] CHK036 Is the rule that only a human decision sets approved stated for every write path including the future MCP save operation? [Security, Spec §FR-032, contracts/README.md]
- [ ] CHK037 Is the absence of any update or delete path for audit entries stated as a requirement and backed by a verification method? [Security, Spec §FR-038, Research R17]
- [ ] CHK038 Are demo persona constraints (demo only, bank demo tenant only, single role each) specified? [Security, Spec §FR-052]

## Compliance and Retention

- [ ] CHK039 Are `REG-AUD-01` and `REG-HITL-01` mapped to concrete satisfying conditions? [Traceability, Spec §FR-029]
- [ ] CHK040 Are retention periods, their source (tier data) and who can change them specified? [Completeness, Spec §FR-048, Clarifications]
- [ ] CHK041 Is the purge process specified including dry-run in `dev` and chain continuity after removal? [Completeness, Spec §FR-049]
- [ ] CHK042 Is the advice label requirement for unverified rules carried into the approval screens? [Consistency, Spec §US1 scenario 2, §FR-028]

## UX and i18n

- [ ] CHK043 Is the seller approve path bounded in taps and are disabled states explained in plain Bahasa? [Clarity, Spec §FR-012, §SC-001]
- [ ] CHK044 Are hidden versus disabled controls specified for separation of duties and open items? [Clarity, Spec §FR-018, §US2 scenario 3]
- [ ] CHK045 Are all new strings (states, chips, errors, notification titles, PDF labels) required in both message files? [Completeness, Spec §FR-055]
- [ ] CHK046 Are Fluent 2 pure-flat constraints stated for the queue, review, audit viewer and bell? [Consistency, Spec §FR-055]

## Dependencies and Assumptions

- [ ] CHK047 Are the interfaces consumed from 006 to 009 named with the exact fields used? [Dependency, Data Model §10, contracts/README.md]
- [ ] CHK048 Is the single-replica assumption behind chain serialization documented with its failure mode? [Assumption, Spec §Assumptions, Research R8]
