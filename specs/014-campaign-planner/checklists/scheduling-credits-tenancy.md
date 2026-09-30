# Scheduling, Credits and Tenancy Checklist: Campaign Planner

**Purpose**: Unit tests for the requirements of 014: are batch scheduling, quota fairness, credits and refunds, tenancy, demo policy and calendar data requirements complete, clear, consistent and measurable before implementation.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

**Chosen focus (assumed, user away)**: dispatch and quota fairness (constitution II, IX, R02), credit reservation and refund correctness (001 ledger), tenancy and demo security (II, XI), rules-as-data calendar integrity (III). Depth: standard release gate. Audience: reviewer at PR time. Out of focus: Guardian internals (007), visual styling already fixed by the brand guidelines.

## Dispatch and Quota Fairness

- [x] CHK001 Is the per-tenant rule "at most 1 plan item, only when the tenant has no queued or running run" stated precisely enough to test, including runs of other kinds? [Clarity, Spec §FR-022]
- [x] CHK002 Is the platform-wide plan in-flight cap specified with its default and its relation to the 001 global concurrency? [Completeness, Spec §FR-022, research R5]
- [x] CHK003 Is it explicit that plan items never bypass the fair queue, queue caps, credit reservation or the 005 rate limiters and fallback rules? [Consistency, Spec §FR-022, FR-028]
- [x] CHK004 Is the dispatch order among eligible items defined (latest start, moment date, item order) and across tenants? [Clarity, Spec §FR-021, research R5]
- [ ] CHK005 Is the throughput target for a 12-item plan measurable with its quota assumption stated? [Measurability, Spec §SC-003, US3 scenario 7]
- [x] CHK006 Are restart and crash behaviors specified (stale claims, failed runs from `SYSTEM_RESTART`, single retry)? [Coverage, Spec §FR-026, FR-027, Edge Cases]
- [x] CHK007 Is double admission of the same item attempt prevented by a stated requirement? [Completeness, Spec §FR-027]
- [x] CHK008 Are the item states and their transitions fully enumerated and consistent between spec and data model (including internal `admitting`)? [Consistency, Spec §FR-029, data-model §5]

## Credits, Estimate and Refunds

- [x] CHK009 Is it clear that confirmation reserves nothing and that each item reserves its own maximum credits only at admission? [Clarity, Spec §FR-020, FR-023]
- [x] CHK010 Is the confirm threshold (earliest item's maximum credits) and the "covered items" computation specified unambiguously? [Clarity, Spec §FR-018, research R9]
- [x] CHK011 Are `waiting_credits` resume and `missed` transitions defined relative to the start window? [Completeness, Spec §FR-024]
- [x] CHK012 Is estimate staleness defined (what changes invalidate the estimate key)? [Clarity, Spec §FR-016, research R9]
- [x] CHK013 Are refund rules for cancelled started items delegated to 001/006 without new ledger semantics, and is the shown refunded amount sourced from the ledger? [Consistency, Spec §FR-044, FR-045, SC-007]
- [x] CHK014 Is "Buat ulang" cost behavior (new run, new estimate and reservation) stated for both series check and needs attention paths? [Completeness, Spec §FR-035, research R11]
- [x] CHK015 Is the per-item estimate required to use N = 1 and the plan engine, consistent with the brief's candidate count? [Consistency, Spec §FR-012, FR-016, FR-058]

## Tenancy and Security

- [x] CHK016 Is tenant derivation only from the session stated for every planner operation, the dispatcher and the reminder job? [Completeness, Spec §FR-047, FR-050]
- [x] CHK017 Is it specified that run plan linkage cannot be set by browser-submitted runs, and how revision runs are linked safely? [Clarity, Spec §FR-048, FR-039]
- [x] CHK018 Does the cross-tenant suite cover every planner operation, custom moments, reminders and dispatcher context? [Coverage, Spec §FR-049]
- [x] CHK019 Is the dispatcher's cross-partition system query justified against constitution II and bounded? [Consistency, plan Complexity Tracking]
- [x] CHK020 Are suspended tenants and removed memberships handled by the dispatcher? [Coverage, Spec §FR-050]
- [x] CHK021 Are demo caps, allowlist extensions and refused demo operations enumerated? [Completeness, Spec §FR-051, research R15]
- [x] CHK022 Are custom moment names and occasion labels screened by G1 and kept out of traces, audit and notifications? [Completeness, Spec §FR-010, FR-041, FR-052, FR-053, FR-058]

## Calendar Data Integrity

- [x] CHK023 Is the prohibition on computing Hijri, lunar and regional dates explicit, with the configured-entry source and verified flag required? [Clarity, Spec §FR-003]
- [x] CHK024 Are "perkiraan" and "Tanggal belum ditetapkan" labelling rules defined for every surface (calendar, plan, reminders)? [Consistency, Spec §FR-004]
- [x] CHK025 Is the effect of a calendar version change on scheduled versus started items specified? [Completeness, Spec §FR-006, Edge Cases]
- [x] CHK026 Is invalid calendar data handling (keep previous valid version) defined? [Coverage, Spec §FR-005]
- [x] CHK027 Are lead times, approval buffer and reminder offsets required to be configuration data, with defaults documented? [Consistency, Spec §FR-042, Assumptions]
- [x] CHK028 Is the time zone rule applied consistently to windows, dispatch and reminders? [Consistency, Spec §FR-009, FR-041]

## Approval and No Auto-Publish

- [x] CHK029 Is it unambiguous that no plan path approves, exports, shares or publishes, and that there is no approve-all? [Clarity, Spec §FR-037, SC-005]
- [x] CHK030 Is the series check explicitly excluded from gating verdicts, approval and export? [Consistency, Spec §FR-036, Clarifications]
