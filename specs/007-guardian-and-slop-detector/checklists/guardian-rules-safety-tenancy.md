# Verdict, Safety and Tenancy Requirements Checklist: Brand Guardian and Slop Detector

**Purpose**: Unit tests for the requirements text of verdict correctness, hard gates, Content Safety, model ceilings, calibration and tenancy (reviewer gate before implementation)
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

Chosen focus (autonomous, no user input): verdict correctness and no silent pass, hard gates and rules as data, Content Safety mapping, model and cost ceilings, calibration governance, tenancy and privacy; depth: formal release gate; audience: PR reviewers and implementers of 008 to 010. Assumptions: UX and copy are covered by `guardian-ux-i18n.md`; rules pack content (008) and Composer rendering (009) are out of scope.

## Requirement Completeness

- [ ] CHK001 Are all phases (code, text, vision first pass, final judge) and their order specified, including when each is skipped? [Completeness, Spec §FR-007, §FR-008]
- [ ] CHK002 Is every Slop check (C01 to C12, T05 to T08, V01 to V10) assigned stages, conditions, severity, fix route and target agent in data? [Completeness, Spec §FR-019, §FR-049, §FR-067]
- [ ] CHK003 Is an evaluator defined for every hard gate of the UMKM template and the 22 enterprise gates, including delegated process gates? [Completeness, Spec §FR-047, Data Model §8]
- [ ] CHK004 Are failure behaviors specified for OCR, embeddings, Content Safety and both vision judges being unavailable? [Completeness, Spec §FR-029, §FR-042, Edge Cases]
- [ ] CHK005 Are the additive verdict fields enumerated completely and marked optional so 006 stays compatible? [Completeness, Spec §FR-002, contracts/guardian-verdict.v1.patch.json]
- [ ] CHK006 Are usage ledger and audit contents specified for every Guardian call and verdict? [Completeness, Spec §FR-031, §FR-070]

## Requirement Clarity

- [ ] CHK007 Is "borderline" defined with explicit inputs (brand and slop distances, margin source, vision gate failures)? [Clarity, Spec §FR-028, Data Model §10]
- [ ] CHK008 Is "loop-ending evaluation" for `always` mode unambiguous (pass, post-only, none-only, last loop, final stage)? [Clarity, Spec §FR-028]
- [ ] CHK009 Is the gated `score` versus `rawScore` rule stated so ranking by 006 is deterministic? [Clarity, Spec §FR-004, Data Model §9 rule 7]
- [ ] CHK010 Is weight renormalization over applicable criteria defined, including the case where no brand criterion applies in-loop? [Clarity, Spec §FR-032, Research R2]
- [ ] CHK011 Are OCR stray-text and disclaimer tolerances expressed as numeric thresholds from the calibration file? [Clarity, Spec §FR-012, §FR-023, Data Model §7]

## Requirement Consistency

- [ ] CHK012 Do the verdict rules (pass, refine, fail) agree with the 006 routing (refine without regenerate does not consume a loop, post findings forwarded on every route)? [Consistency, Spec §FR-034 to §FR-037, 006 §FR-044]
- [ ] CHK013 Are the Content Safety mappings identical in spec, data model and constitution V (0 pass, 2 needs review, 4+ BLOCKER)? [Consistency, Spec §FR-040, Constitution V]
- [ ] CHK014 Do Slop gate marks (75, 60 to 74, below 60) match doc 20 and synthesis C12 everywhere? [Consistency, Spec §FR-035, §FR-067]
- [ ] CHK015 Are rule id ownership boundaries between 007 (`SLP-*`, `GRD-*`, `BRD-PAL-*`), 006 (`SLP-T01` to `T04`) and 008 packs consistent across spec, data model and contracts? [Consistency, Assumptions, Data Model §13]
- [ ] CHK016 Are effort values and deployments consistent with constitution IX and 00-conventions (Luna `xhigh`, Sol `high`, no Astra, no `max`)? [Consistency, Spec §FR-025, §FR-027, §FR-030]

## Acceptance Criteria Quality

- [ ] CHK017 Can SC-002 (95% catch rate, at most 10% false fails) be measured on a defined labeled set? [Measurability, Spec §SC-002, §FR-064]
- [ ] CHK018 Is the kappa target tied to specific gates and a specific label set? [Measurability, Spec §SC-003]
- [ ] CHK019 Are cost targets per tier stated with the ledger as the measurement source? [Measurability, Spec §SC-005]

## Scenario and Edge Case Coverage

- [ ] CHK020 Are requirements defined for candidates without a product and without people (not applicable gates)? [Coverage, Edge Cases]
- [ ] CHK021 Is the product label text excluded from stray-text checks and used for fidelity instead? [Coverage, Spec §FR-012, Edge Cases]
- [ ] CHK022 Is idempotent re-evaluation after restart specified? [Coverage, Spec §FR-050]
- [ ] CHK023 Is cancellation during an evaluation specified (no events after `run.cancelled`, usage still recorded)? [Coverage, Edge Cases]

## Security, Privacy and Tenancy

- [ ] CHK024 Is the tenant for every Guardian read and write taken only from the session context, including sameness history? [Tenancy, Spec §FR-072, Constitution II]
- [ ] CHK025 Is the cross-tenant negative test scope (report, evidence links, fingerprints) explicitly required? [Tenancy, Spec §FR-072, §SC-009]
- [ ] CHK026 Are data residency and transient cross-region processing (East US, East US 2) stated and tied to the 001 consent disclosure? [Privacy, Spec §FR-052]
- [ ] CHK027 Is face handling limited to presence detection with no identification or face embeddings? [Privacy, Spec §FR-018]
- [ ] CHK028 Are calibration images required to be consented and free of customer data? [Privacy, Spec §FR-066]
- [ ] CHK029 Is it explicit that model free text and fix hints never reach users or events? [Security, Spec §FR-005, §FR-054]

## Governance and Calibration

- [ ] CHK030 Is it specified who may change thresholds and how (reviewed file change, no tenant control)? [Governance, Clarifications Q5, Spec §FR-062]
- [ ] CHK031 Is the uncalibrated behavior (non-gate checks capped at MINOR) specified and visible in the report? [Governance, Spec §FR-063]
- [ ] CHK032 Is the per-engine override precedence documented? [Clarity, Data Model §7]
