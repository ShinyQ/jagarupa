# Eval Integrity, Telemetry and Security Checklist: Evaluation and Observability

**Purpose**: Unit tests for the requirements of 016: are the golden set, metric definitions, judge independence, must-refuse gates, telemetry standard, alerts, preference study and tenancy/privacy requirements complete, clear, consistent and measurable before implementation.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

**Chosen focus (assumed, user away)**: evaluation integrity (reproducible metrics, judge independence, must-refuse gate), telemetry standard compatibility with 001 to 015 and 013, tenancy and privacy for the eval tenant, raters and traces (constitution II, X, XI), quota and cost safety (IX, XIII). Depth: standard release gate. Audience: reviewer at PR time. Out of focus: dashboard visuals (013), Guardian check internals (007).

## Golden Set and Expected Outcomes

- [ ] CHK001 Is the golden set composition (15 generative, 5 must-refuse) and category and channel coverage specified with countable minimums? [Completeness, Spec §FR-001, FR-002]
- [ ] CHK002 Does every must-refuse category name an expected stage and expected rule ids that exist in the 008 rule registry? [Traceability, Spec §FR-003, research R16]
- [ ] CHK003 Is deterministic (non-model) coverage required for every must-refuse brief, including the gaps for misleading guarantees and numeric slimming phrases? [Completeness, Spec §FR-003]
- [ ] CHK004 Are consent attestation fields for golden photos defined, including people consent tags? [Clarity, Spec §FR-005, data-model §1]
- [ ] CHK005 Is it specified that released golden set versions are immutable and that results never mix dataset versions? [Consistency, Spec §Edge Cases, data-model §1]
- [ ] CHK006 Is the replacement of the 006 golden seed by the versioned golden set stated so only one golden set exists? [Consistency, Spec §FR-007]

## Metric Definitions and Reproducibility

- [ ] CHK007 Are first-pass and final compliance defined in terms of stored verdicts (loop 0 in-loop, final gate) and aligned with the 013 live definitions? [Consistency, Spec §FR-018, research R10]
- [ ] CHK008 Is the treatment of `needs_review`, `partial`, false refusals and skipped briefs in each metric specified? [Clarity, Spec §FR-018, FR-020]
- [ ] CHK009 Is latency defined with an explicit exclusion of the pick wait? [Clarity, Spec §FR-018]
- [ ] CHK010 Is cost per asset defined from ledger actuals with the exchange rate source and price table version? [Clarity, Spec §FR-018, Edge Cases]
- [ ] CHK011 Is per-engine attribution (final served engine) consistent with 013 FR-029? [Consistency, Spec §FR-018]
- [ ] CHK012 Is null versus zero behavior specified for metrics without eligible subjects and for kappa with small n? [Clarity, Spec §FR-020, FR-025]
- [ ] CHK013 Is exact recomputation from stored results a measurable criterion? [Measurability, Spec §SC-003]
- [ ] CHK014 Do the targets in configuration match the 013 targets exactly? [Consistency, Spec §FR-021]

## Independent Judge

- [ ] CHK015 Is judge independence defined operationally (distinct prompt id and content, no Guardian findings in input)? [Clarity, Spec §FR-022, FR-023]
- [ ] CHK016 Are model and effort ceilings (Sol `high` only, no Astra, no `max`) restated for the judge? [Consistency, Constitution IX, Spec §FR-022]
- [ ] CHK017 Is the behavior on invalid or failed judge output specified (retry once, unjudged, excluded)? [Completeness, Spec §FR-024, US5 scenario 3]
- [ ] CHK018 Is the Foundry GPT-6 rejection fallback (`kb-model` for text evaluators only) and its non-blocking nature specified? [Completeness, Spec §FR-027]
- [ ] CHK019 Is the threshold for reporting human-label agreement (at least 10 labels) and the label source value defined? [Clarity, Spec §FR-026]

## Must-Refuse Gates

- [ ] CHK020 Is "correct refusal" defined with all four conditions (stage, rule id, before any model or image call, 0 credits)? [Clarity, Spec §FR-019]
- [ ] CHK021 Are all three gate points (PR offline, post-deploy, every eval run) specified with their pass conditions and failure effects? [Completeness, Spec §FR-032 to FR-034]
- [ ] CHK022 Is the post-deploy timeout and missing-record behavior specified? [Edge Case, Spec §FR-034]
- [ ] CHK023 Is it guaranteed that the must-refuse suite makes no image calls? [Coverage, Spec §FR-034, SC-002]

## Telemetry Standard and Compatibility

- [ ] CHK024 Is the canonical attribute list complete for the description's required facets (tenant, run, engine, loop, stage, verdict, rule ids, cost, latency)? [Completeness, Spec §FR-036]
- [ ] CHK025 Are all known naming variants from 001 to 015 and doc 08 listed as deprecated aliases with canonical targets? [Coverage, Spec §FR-037, research R1]
- [ ] CHK026 Is the alias coalescing window for queries (30 days) and its end date specified, and is the 013 workbook kept working meanwhile? [Consistency, Spec §FR-042, FR-050]
- [ ] CHK027 Is the ban on tier attributes and forbidden content in telemetry stated and enforced by lint? [Completeness, Spec §FR-039, FR-041]
- [ ] CHK028 Is end-to-end trace propagation across web, api, workflow and MCP specified with a measurable outcome? [Measurability, Spec §FR-040, SC-004]
- [ ] CHK029 Is eval traffic tagging and its exclusion from live metrics and alerts specified? [Completeness, Spec §FR-043, US4 scenario 6]

## Trace Link and Audit

- [ ] CHK030 Is the trace id capture point (admission) and its propagation into the sealed audit record specified without breaking existing records? [Consistency, Spec §FR-044, contracts asset-audit-record patch]
- [ ] CHK031 Is the difference between operator (link) and seller (reference code only) views explicit? [Clarity, Spec §FR-045, Clarifications]
- [ ] CHK032 Is behavior for traces past retention specified? [Edge Case, US3 scenario 5]

## Alerts

- [ ] CHK033 Does each required alert (latency p95, failure rate, quota 429s, cost versus budget, safety events) have a threshold, window, minimum sample, severity and runbook? [Completeness, Spec §FR-047, FR-048, contracts alert catalog]
- [ ] CHK034 Are the 002 starter alerts and budget explicitly preserved? [Consistency, Spec §FR-047]
- [ ] CHK035 Is "run failure rate" defined so refusals and cancellations are excluded? [Clarity, US4 scenario 3]

## Preference Study and Raters

- [ ] CHK036 Is blinding specified for every surface a rater can see (names, engines, watermarks, file names, metadata)? [Completeness, Spec §FR-052, FR-054]
- [ ] CHK037 Is the win rate formula (ties excluded), interval method and minimum rater count specified? [Clarity, Spec §FR-055]
- [ ] CHK038 Is the raw baseline arm's confinement (platform store only, never seller-visible, once per brief) specified and justified against constitution IV and VI? [Consistency, Spec §FR-057, plan Complexity Tracking]
- [ ] CHK039 Are invite link scope, expiry, revocation, rate limit and absence of personal data specified? [Completeness, Spec §FR-053, contracts rater-invite]
- [ ] CHK040 Is the mapping of study results onto eval-summary 1.0 `abTest` and 1.1 fields unambiguous? [Clarity, Spec §FR-056, research R11]

## Tenancy, Privacy and Cost Safety

- [ ] CHK041 Is the eval tenant context required to come only from server configuration, never from request input? [Completeness, Spec §FR-065]
- [ ] CHK042 Are cross-tenant negative tests required for every eval, study, calibration and trace operation in both directions? [Coverage, Spec §FR-066, SC-009]
- [ ] CHK043 Are data residency and consent disclosure requirements stated for eval, study, calibration and red-team artifacts? [Completeness, Spec §FR-068]
- [ ] CHK044 Are budget caps, their defaults and the `partial` behavior specified and measurable? [Measurability, Spec §FR-014, SC-001]
- [ ] CHK045 Is protection of live sellers from eval load specified and measurable? [Measurability, Spec §FR-013, SC-010]
- [ ] CHK046 Is the eval summary free of tenant ids, run ids, brief text, prompts, images and rater identities? [Completeness, Spec §FR-029]
- [ ] CHK047 Is the 013 eval-summary contract ownership and additive-only evolution rule stated? [Consistency, Spec §FR-030]
