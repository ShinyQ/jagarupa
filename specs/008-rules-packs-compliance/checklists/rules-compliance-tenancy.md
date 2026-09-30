# Compliance, Override and Tenancy Requirements Checklist: Rules Packs and Compliance Engine

**Purpose**: Unit tests for the requirements text of rules-as-data, resolution, deterministic-first evaluation, override policy, required disclaimers, halal lifecycle, tenancy, privacy, the explanation UX and the Foundry IQ UMKM playbook (reviewer gate before implementation)
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

Chosen focus (autonomous, no user input): compliance correctness and no silent pass, rules as data and versioning, override policy and audit, exact legal text, halal dates, tenancy and privacy, plus the seller and console explanation UX and i18n; depth: formal release gate; audience: PR reviewers and implementers of 008 and consumers in 009 and 010. UMKM only (constitution v2.0.0, descope 2026-09-30). Assumptions: channel pack content (009) and approval UI (010) are out of scope; there is no pack editor; rule wording itself is unverified research and is judged only for completeness and traceability, not legal correctness.

## Requirement Completeness

- [x] CHK001 Are all pack-level and rule-level fields required by the feature request (id, bilingual title, legal source, severity, check type, parameters, bilingual fix hint, verified, effective dates) specified? [Completeness, Spec §FR-001, §FR-002]
- [x] CHK002 Is every rule of doc 07 section 5 (29) plus `HAL-05` assigned to a pack with severity, check type and evaluator? [Completeness, Spec §FR-053, contracts/pack-catalog.md]
- [x] CHK003 Is an owner (this feature, 003, 007, 009) specified for every rule that this feature does not decide itself? [Completeness, Spec §FR-042, §FR-043]
- [x] CHK005 Are failure behaviors specified for an unreachable pack store, an unpublished referenced pack, an unavailable LLM, and a failed blocklist sync? [Completeness, Spec §FR-015, §FR-030, §FR-045, Edge Cases]
- [x] CHK006 Are the audit contents of confirmations and the run audit additions (including playbook version and status) enumerated? [Completeness, Spec §FR-048, §FR-068]
- [x] CHK007 Are the must-refuse golden cases (fake halal, cure claim) each mapped to a deterministic BLOCKER rule? [Completeness, Spec §FR-056, §SC-001]

## Requirement Clarity

- [x] CHK008 Is "tighten only" defined as a closed list of allowed changes so that publish-time validation is testable? [Clarity, Spec §FR-010, Clarifications Q1, Data Model §1]
- [x] CHK009 Is the pack version used by a run unambiguous (latest effective at run start, pinned, brand reference as minimum)? [Clarity, Spec §FR-012, §FR-014, Clarifications Q2]
- [ ] CHK010 Is the LLM severity cap stated with the exact corroboration condition (same rule, overlapping span)? [Clarity, Spec §FR-028, Research R8] (Gap: FR-028 says "same span" and Clarifications Q5 "same text" while Research R8 says "overlaps the span"; the corroboration condition is not stated identically)
- [x] CHK011 Are lexicon matching semantics (word boundaries, normalization, exceptions, context conditions) specified precisely enough to predict "aman" versus "keamanan" and "top" versus "topping"? [Clarity, Spec §FR-019, Edge Cases, Research R4]
- [x] CHK012 Is "exact string" at the final gate defined with explicit OCR tolerance profiles rather than a similarity ratio? [Clarity, Spec §FR-041, Research R7]
- [x] CHK013 Are halal status and `HAL-05` dates defined with a time zone, a notice window and exemption conditions? [Clarity, Spec §FR-059, §FR-060, Edge Cases]

## Requirement Consistency

- [x] CHK014 Do severities in the pack catalog match docs 04 and 07, with every deviation (for example `EPI-01` MINOR) stated and justified? [Consistency, Spec §FR-053, contracts/pack-catalog.md]
- [x] CHK015 Is the rule id pattern identical across the pack schema, findings, the 006 brief and the Guardian verdict? [Consistency, contracts/rules-pack.v1, 006 guardian-verdict.v1]
- [ ] CHK016 Do pack references and ids agree with the 004 category mapping and resolved Brand examples (`global/uupk-id`, `reg/halal-id`, `global/umkm-id`)? [Consistency, Spec §FR-017, 004 contracts/catalogs.md] (Gap: 004 catalogs.md always-list and category_packs.yaml globalPacks omit `global/umkm-id`, which 008 selection.yaml always applies; not reconciled in either spec)
- [x] CHK017 Are pre-check results deterministic-only everywhere they are described (spec, research, quickstart), with no LLM at admission? [Consistency, Spec §FR-031, Research R8]
- [x] CHK018 Is the MAJOR confirmation flow consistent between the brief (`majorConfirmations`), admission errors and the run confirmation operation? [Consistency, Spec §FR-047, §FR-051, contracts/campaign-brief.v1.patch.json]

## Override Policy and Audit

- [x] CHK019 Is it specified that no role and no stage can confirm a BLOCKER, including via the brief at run start? [Coverage, Spec §FR-046, US5]
- [x] CHK021 Is invalidation of a confirmation after evidence changes specified? [Edge Case, Spec §FR-050]
- [x] CHK022 Is it specified what 010 must block on (open MAJOR findings)? [Dependency, contracts/README.md]

## Tenancy, Privacy and Security

- [x] CHK023 Is tenant derivation from the session stated for every operation and is pack `binding` excluded from responses? [Coverage, Spec §FR-064, contracts/openapi.rules.yaml]
- [x] CHK024 Does the cross-tenant test scope cover packs, snapshots, confirmations and playbook queries free of tenant data? [Coverage, Spec §FR-065, §FR-086]
- [x] CHK025 Is confirmation reason text excluded from events, logs and telemetry? [Privacy, Spec §FR-048, Edge Cases, Data Model §6]
- [x] CHK026 Are demo-session permissions for pre-check, "Tanya aturan", confirmation and publish explicit? [Coverage, Spec §FR-066]
- [x] CHK027 Is the blocklist sync limited to unconditional must-refuse lexicons so G1 cannot refuse legitimate briefs? [Clarity, Spec §FR-057, Research R11]

## Model and Cost Ceilings

- [ ] CHK028 Are the only allowed deployments and efforts for the LLM pass, the playbook knowledge base (`kb-model`) and the playbook agent (`chat`, fallback `kb-model`) stated, with fallbacks and timeouts? [Clarity, Spec §FR-026, §FR-071, §FR-080, Constitution IX] (Gap: FR-081 direct mode names the `chat` completion but not its effort or a `chat-fallback` retry, and FR-081 gives no value for the agent's timeout before the first token)
- [x] CHK029 Is LLM output treated as data (verbatim span check, unknown ids dropped, no model-set severity)? [Coverage, Spec §FR-027]

## Explanation UX and i18n

- [x] CHK030 Is the advice label wording and placement specified for findings, rules and summary screens in both languages? [Clarity, Spec §FR-034]
- [x] CHK031 Are seller (casual Bahasa) explanations required in the pack for every rule in both languages, and is showing agent fix hints as the explanation forbidden? [Coverage, Spec §FR-033]
- [x] CHK032 Is the finding presentation order and grouping specified? [Clarity, Spec §FR-035]
- [x] CHK033 Are the confirm reasons and the "lainnya" text limits specified for the confirmation sheet? [Clarity, Spec §FR-047]
- [x] CHK034 Is the pre-check latency target measurable from the user's perspective? [Measurability, Spec §FR-025, §SC-003]
- [x] CHK035 Is the read-only rules view scoped to exclude edit controls and other tenants' packs? [Coverage, Spec §FR-063, US7]

## Acceptance Criteria Quality

- [x] CHK036 Are the benign false-positive limits (0 BLOCKER, at most 5% MAJOR) tied to a defined fixture set size? [Measurability, Spec §SC-002]
- [x] CHK037 Is "0 UMKM rubric gates not_evaluated because of missing rules evaluators" verifiable by a named test? [Measurability, Spec §SC-012, Research R12]
- [x] CHK038 Is the publish-to-effect time measurable and consistent between FR-007 and SC-006? [Consistency, Spec §FR-007, §SC-006]

## UMKM Playbook and "Tanya aturan"

- [x] CHK039 Is it unambiguous that playbook guidance can never create, clear or change a finding, severity, disclaimer, rule parameter or asset text? [Clarity, Spec §FR-074, §SC-016, §SC-017]
- [x] CHK040 Are the retrieval efforts (`minimal` in the workflow, `low` in direct mode), limits (5 rule ids, 3 citations, 10 s) and cache key specified? [Clarity, Spec §FR-072, §FR-076, §FR-081]
- [x] CHK041 Is degraded behavior specified for an unready knowledge base, a failed model path (S4, `ga_minimal`), an unavailable agent (direct mode) and both unavailable (`ASK_UNAVAILABLE`)? [Completeness, Spec §FR-076, §FR-081, US8]
- [x] CHK042 Are screening requirements stated for passages (G3) and agent tool responses (`jr-guardrail` tool call and tool response controls), with the user-visible notice? [Coverage, Spec §FR-075]
- [x] CHK043 Is "no stored question or answer text" stated together with what telemetry is kept? [Privacy, Spec §FR-083, §SC-017]
- [x] CHK044 Are the Foundry IQ object names (`playbooks`, `ks-playbooks`, `kb-umkm-playbook`, `jr-kb-playbook-mcp`, `jr-playbook-agent`) consistent across spec, plan, contracts and tasks, and created only by provisioning? [Consistency, Spec §FR-071]
- [ ] CHK045 Is the citation shape identical in rule-finding, playbook-guidance and playbook-ask-event contracts? [Consistency, Spec §FR-073, contracts/] (Gap: playbook-ask-event.v1 citation adds required `marker` and allows `playbookVersion: null`, unlike the rule-finding.v1 and playbook-guidance.v1 `playbookCitation` shape)
- [ ] CHK046 Is the probe-set success bar (5 of 6 correct rule ids, 3 of 3 out-of-scope) tied to a named test and to the S4 check? [Measurability, Spec §FR-084, §SC-013] (Gap: T073 `test_probe_set_through_ask` asserts 5 of 6 cited rule ids but only checks that out-of-scope answers complete, not that 3 of 3 are answered as not covered)
- [x] CHK047 Is it specified that every approval request for the 011 tool `jagarupa_campaigns` (or any non-knowledge-base tool) on the shared agent is refused for all tenants, before execution, without forwarding it to the browser? [Coverage, Spec §FR-087, §SC-018]

Removed by descope (2026-09-30): CHK004 (enterprise disclaimers by product and promo type), CHK020 (enterprise countersign role matrix).

