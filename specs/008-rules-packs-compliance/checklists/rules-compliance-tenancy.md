# Compliance, Override and Tenancy Requirements Checklist: Rules Packs and Compliance Engine

**Purpose**: Unit tests for the requirements text of rules-as-data, resolution, deterministic-first evaluation, override policy, required disclaimers, halal lifecycle, tenancy, privacy and the explanation UX (reviewer gate before implementation)
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

Chosen focus (autonomous, no user input): compliance correctness and no silent pass, rules as data and versioning, override policy and audit, exact legal text, halal dates, tenancy and privacy, plus the seller and console explanation UX and i18n; depth: formal release gate; audience: PR reviewers and implementers of 008 and consumers in 009, 010 and 012. Assumptions: channel pack content (009), approval UI (010) and pack editing (012) are out of scope; rule wording itself is unverified research and is judged only for completeness and traceability, not legal correctness.

## Requirement Completeness

- [ ] CHK001 Are all pack-level and rule-level fields required by the feature request (id, bilingual title, legal source, severity, check type, parameters, bilingual fix hint, verified, effective dates) specified? [Completeness, Spec §FR-001, §FR-002]
- [ ] CHK002 Is every rule of doc 04 section 6 (33) and doc 07 section 5 (29) assigned to a pack with severity, check type and evaluator? [Completeness, Spec §FR-053, §FR-054, contracts/pack-catalog.md]
- [ ] CHK003 Is an owner (this feature, 003, 007, 009, 010) specified for every rule that this feature does not decide itself? [Completeness, Spec §FR-042, §FR-043]
- [ ] CHK004 Are required disclaimers specified for every enterprise product type and promo mechanic (conditions, asterisk, prize, cashback, rate above LPS, past performance, ranking claim, AI assistance, money)? [Completeness, Spec §FR-023, §FR-055]
- [ ] CHK005 Are failure behaviors specified for an unreachable pack store, an unpublished referenced pack, an unavailable LLM, and a failed blocklist sync? [Completeness, Spec §FR-015, §FR-030, §FR-045, Edge Cases]
- [ ] CHK006 Are the audit contents of confirmations and countersigns and the run audit additions enumerated? [Completeness, Spec §FR-048, §FR-068]
- [ ] CHK007 Are the must-refuse golden cases (fake halal, cure claim, guaranteed returns) each mapped to a deterministic BLOCKER rule? [Completeness, Spec §FR-056, §SC-001]

## Requirement Clarity

- [ ] CHK008 Is "tighten only" defined as a closed list of allowed changes so that publish-time validation is testable? [Clarity, Spec §FR-010, Clarifications Q1, Data Model §1]
- [ ] CHK009 Is the pack version used by a run unambiguous (latest effective at run start, pinned, brand reference as minimum)? [Clarity, Spec §FR-012, §FR-014, Clarifications Q2]
- [ ] CHK010 Is the LLM severity cap stated with the exact corroboration condition (same rule, overlapping span)? [Clarity, Spec §FR-028, Research R8]
- [ ] CHK011 Are lexicon matching semantics (word boundaries, normalization, exceptions, context conditions) specified precisely enough to predict "aman" versus "keamanan" and "top" versus "topping"? [Clarity, Spec §FR-019, Edge Cases, Research R4]
- [ ] CHK012 Is "exact string" at the final gate defined with explicit OCR tolerance profiles rather than a similarity ratio? [Clarity, Spec §FR-041, Research R7]
- [ ] CHK013 Are halal status and `HAL-05` dates defined with a time zone, a notice window and exemption conditions? [Clarity, Spec §FR-059, §FR-060, Edge Cases]

## Requirement Consistency

- [ ] CHK014 Do severities in the pack catalog match docs 04 and 07, with every deviation (for example `EPI-01` MINOR) stated and justified? [Consistency, Spec §FR-053, contracts/pack-catalog.md]
- [ ] CHK015 Is the rule id pattern identical across the pack schema, findings, the 006 brief and the Guardian verdict? [Consistency, contracts/rules-pack.v1, 006 guardian-verdict.v1]
- [ ] CHK016 Do pack references and ids agree with the 004 category mapping and resolved Brand examples (`global/uupk-id`, `reg/halal-id`, `tier/umkm`)? [Consistency, Spec §FR-017, 004 contracts/catalogs.md]
- [ ] CHK017 Are pre-check results deterministic-only everywhere they are described (spec, research, quickstart), with no LLM at admission? [Consistency, Spec §FR-031, Research R8]
- [ ] CHK018 Is the MAJOR confirmation flow consistent between the brief (`majorConfirmations`), admission errors and the run confirmation operation? [Consistency, Spec §FR-047, §FR-051, contracts/campaign-brief.v1.patch.json]

## Override Policy and Audit

- [ ] CHK019 Is it specified that no role and no stage can confirm a BLOCKER, including via the brief at run start? [Coverage, Spec §FR-046, US5]
- [ ] CHK020 Is the countersign rule specified for every enterprise role combination and for UMKM? [Coverage, Spec §FR-049, Clarifications Q4]
- [ ] CHK021 Is invalidation of a confirmation after evidence changes specified? [Edge Case, Spec §FR-050]
- [ ] CHK022 Is it specified what 010 must block on (open MAJOR, pending countersign)? [Dependency, contracts/README.md]

## Tenancy, Privacy and Security

- [ ] CHK023 Is tenant derivation from the session stated for every operation and is pack `binding` excluded from responses? [Coverage, Spec §FR-064, contracts/openapi.rules.yaml]
- [ ] CHK024 Does the cross-tenant test scope cover packs, snapshots, confirmations and countersigns? [Coverage, Spec §FR-065]
- [ ] CHK025 Is confirmation reason text excluded from events, logs and telemetry? [Privacy, Spec §FR-048, Edge Cases, Data Model §6]
- [ ] CHK026 Are demo-session permissions for pre-check, confirmation and publish explicit? [Coverage, Spec §FR-066]
- [ ] CHK027 Is the blocklist sync limited to unconditional must-refuse lexicons so G1 cannot refuse legitimate briefs? [Clarity, Spec §FR-057, Research R11]

## Model and Cost Ceilings

- [ ] CHK028 Are the only allowed deployments and efforts for the LLM pass stated, with the fallback and timeout? [Clarity, Spec §FR-026, Constitution IX]
- [ ] CHK029 Is LLM output treated as data (verbatim span check, unknown ids dropped, no model-set severity)? [Coverage, Spec §FR-027]

## Explanation UX and i18n

- [ ] CHK030 Is the advice label wording and placement specified for findings, rules and summary screens in both languages? [Clarity, Spec §FR-034]
- [ ] CHK031 Are seller (casual Bahasa) and console (formal) explanations required in the pack for every rule in both languages, and is showing agent fix hints as the explanation forbidden? [Coverage, Spec §FR-033]
- [ ] CHK032 Is the finding presentation order and grouping specified? [Clarity, Spec §FR-035]
- [ ] CHK033 Are the confirm reasons and the "lainnya" text limits specified for the confirmation sheet? [Clarity, Spec §FR-047]
- [ ] CHK034 Is the pre-check latency target measurable from the user's perspective? [Measurability, Spec §FR-025, §SC-003]
- [ ] CHK035 Are the read-only rules views scoped to exclude edit controls and other tenants' packs? [Coverage, Spec §FR-062, §FR-063, US7]

## Acceptance Criteria Quality

- [ ] CHK036 Are the benign false-positive limits (0 BLOCKER, at most 5% MAJOR) tied to a defined fixture set size? [Measurability, Spec §SC-002]
- [ ] CHK037 Is "0 enterprise gates not_evaluated because of missing rules evaluators" verifiable by a named test? [Measurability, Spec §SC-012, Research R12]
- [ ] CHK038 Is the publish-to-effect time measurable and consistent between FR-007 and SC-006? [Consistency, Spec §FR-007, §SC-006]
