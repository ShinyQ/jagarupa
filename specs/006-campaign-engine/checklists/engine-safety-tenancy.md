# Engine, Safety and Tenancy Requirements Checklist: Campaign Engine and Studio

**Purpose**: Unit tests for the requirements text of the engine workflow, guardrails, fidelity, cost and tenancy (reviewer gate before implementation)
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

Chosen focus (autonomous, no user input): security, tenancy, safety guardrails (G1, G3), product fidelity, model and cost ceilings, loop correctness; depth: formal release gate; audience: reviewers of the PR and implementers of 007 to 010 hooks. Assumptions: UX and copy quality are covered by `studio-ux-i18n.md`; Guardian scoring internals are out of scope (007).

## Requirement Completeness

- [x] CHK001 Are all admission checks and their order specified, including brand, product, engine and estimate checks before the credit reservation? [Completeness, Spec §FR-008, §FR-012]
- [x] CHK002 Are the G1 screened fields, check types, blocklists and fail-closed behavior all specified? [Completeness, Spec §FR-009]
- [x] CHK003 Is the rules pre-check hook behavior defined for BLOCKER, MAJOR and absent packs (before 008 lands)? [Completeness, Spec §FR-010]
- [x] CHK004 Are the data sources that pass through G3 enumerated (library verbalizations, brand-book passages, similar-asset results)? [Completeness, Spec §FR-048]
- [x] CHK005 Are reference exclusion rules complete for logos, unconsented people, quarantined, safety-flagged, non-primary duplicates and other tenants? [Completeness, Spec §FR-023]
- [x] CHK006 Is every hook given a default behavior that cannot produce a silent pass? [Completeness, Spec §FR-043, §FR-056, §FR-057, US4 scenario 5]
- [x] CHK007 Are all terminal failure codes and their refund behavior listed? [Completeness, Spec §FR-064, contracts/error-codes.md]
- [ ] CHK008 Are audit record contents specified for every final result (brief, references, pack versions, models with effort, engines, findings, loops, cost)? [Completeness, Spec §FR-058]
  - Note: FR-058 lists the contents, but `audit_record` (campaign/executors/save.py) carries only ids and references: brief, structured brief, shot specs and composite records are reachable only through the run and candidate docs, credits and cost are not in the record, and only the final copy is kept (rewrite count, no earlier copy version).

## Requirement Clarity

- [x] CHK009 Is "composite-back" defined with measurable parameters (feather width, shadow handling, color match scope) rather than adjectives? [Clarity, Spec §FR-034, §FR-035]
- [x] CHK010 Is the quota-aware rule for reducing N stated with explicit conditions and allowed values? [Clarity, Spec §FR-038]
- [x] CHK011 Is the "best candidate" selection rule unambiguous, including ties and unscored candidates? [Clarity, Spec §FR-046]
- [x] CHK012 Is it clear which waits count toward the 10-minute active deadline and which do not? [Clarity, Spec §FR-017]
- [x] CHK013 Are loop-consuming events (regenerate findings, content-filter retries) distinguished from non-consuming ones (post fixes, quota waits)? [Clarity, Spec §FR-044, §FR-045]

## Requirement Consistency

- [x] CHK014 Does the loop cap in the spec (2) match the rubric source (004 `refine.max_loops`) and the single campaign profile assumptions without any tier field or branch? [Consistency, Spec §FR-015, Assumptions]
- [x] CHK015 Are Content Safety thresholds for images consistent with constitution V and delegated to 005 without redefinition? [Consistency, Spec §FR-032, Dependencies]
- [x] CHK016 Is the model policy (Luna `xhigh`, Sol `high` ceiling, no Astra, no `max`) stated identically wherever agents are specified? [Consistency, Spec §FR-018, §FR-025, §FR-052, §FR-071]
- [x] CHK017 Are event additions consistent with the 001 additive rule (no field removals, no combinators, no tenant ids)? [Consistency, Spec §FR-059, contracts/README.md]

## Acceptance Criteria Quality

- [x] CHK018 Can "0 image requests include a logo asset" be objectively measured from recorded reference sets? [Measurability, Spec §SC-003, §FR-024]
- [x] CHK019 Is the must-refuse criterion measurable against a named golden set with a zero-credit condition? [Measurability, Spec §SC-004]
- [x] CHK020 Is cancellation latency defined with a measurable bound and reconciliation check? [Measurability, Spec §SC-008, §FR-063]

## Scenario and Edge Coverage

- [x] CHK021 Are requirements defined for all drafts being blocked or failing during the draft stage? [Coverage, Edge Cases, Spec §FR-064]
- [x] CHK022 Are requirements defined for api restart during a pick wait (in-process gate lost)? [Coverage, Edge Cases, Gap]
- [x] CHK023 Are requirements defined for the chat deployment and its fallback both failing? [Coverage, Spec §FR-019, Edge Cases]
- [x] CHK024 Is behavior specified when a reference asset is deleted between loops? [Coverage, Edge Cases]
- [x] CHK025 Are non-generative channels (food delivery, marketplace main) excluded from every image call path? [Coverage, Spec §FR-037, constitution IV]

## Tenancy and Privacy

- [x] CHK026 Is the cross-tenant negative suite scope enumerated for every new operation (options, estimate, precheck, detail, links, pick, chips, pin, replay)? [Coverage, Spec §FR-069, §SC-012]
- [x] CHK027 Are event payload restrictions (no prompts, user free text, URLs, binaries) specified and testable? [Clarity, Spec §FR-059]
- [x] CHK028 Are telemetry redaction rules stated for brief text and prompts? [Completeness, Spec §FR-070]
- [x] CHK029 Are demo-session permissions for start, cancel, pick, replay, pins and chips explicitly defined? [Completeness, Spec §FR-072]
- [x] CHK030 Is data residency for candidates and replays stated (Indonesia Central) and processing outside Indonesia covered by existing consent text? [Completeness, Spec §FR-036, Assumptions]
