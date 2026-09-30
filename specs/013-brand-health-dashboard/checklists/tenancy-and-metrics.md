# Tenancy, Security and Metric Definitions Checklist: Brand Health Dashboard

**Purpose**: Unit tests for the requirements of 013: are tenancy, operator access, privacy, metric definitions and dashboard UX requirements complete, clear, consistent and measurable before implementation.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

**Chosen focus (assumed, user away)**: tenancy and operator security (constitution II, XI), metric definition clarity and consistency with 001 to 012 and docs 16/20/05, and UX states for console, seller card and operator view. Depth: standard release gate. Audience: reviewer at PR time. Out of focus: 016 eval pipeline internals, visual design details already fixed by the brand guidelines.

## Tenancy and Access Control

- [ ] CHK001 Is it explicit that tenant identity for every health operation comes only from the verified session and never from filters, addresses or headers set by the browser? [Completeness, Spec §FR-002]
- [ ] CHK002 Is the behavior for filter ids that belong to another tenant specified as indistinguishable from not found? [Clarity, Spec §FR-003]
- [ ] CHK003 Are cache isolation requirements defined so that identical filters from two tenants can never share a result? [Completeness, Spec §FR-004]
- [ ] CHK004 Are drill-down links required to point only to pages the viewer's tenant can already open? [Coverage, Spec §FR-020, data-model §5]
- [ ] CHK005 Is the operator identity source (allowlist, signed session flag, api re-check) specified, including who maintains the allowlist? [Clarity, Spec §FR-005, Clarifications]
- [ ] CHK006 Are demo sessions and enterprise Admins explicitly excluded from operator access, with auditing of refused attempts? [Coverage, Spec §FR-005, US9 scenario 4]
- [ ] CHK007 Is the list of data the operator view MUST NOT show complete (brief text, prompts, images, finding text, asset links, member identities)? [Completeness, Spec §FR-006]
- [ ] CHK008 Is the operator cross-tenant read justified against constitution II and bounded to aggregates? [Consistency, plan Complexity Tracking]
- [ ] CHK009 Are exports required to contain only the caller's tenant data and to be audited without metric values? [Completeness, Spec §FR-007, FR-041]
- [ ] CHK010 Is the read-only nature of every health operation and its demo policy stated, including the audit write as the only side effect? [Clarity, Spec §FR-053]

## Metric Definitions

- [ ] CHK011 Are first-pass and final compliance defined on stored Guardian stages (loop 0 in-loop pass; every final subject pass) rather than on events with short retention? [Clarity, Spec §Terms, research R4]
- [ ] CHK012 Is it unambiguous which runs are excluded from quality rates (cancelled, platform failures) and where the platform failure codes are listed? [Clarity, Spec §Terms, data-model §4]
- [ ] CHK013 Is the difference between Guardian first-pass and approval first-time-right stated so that the two are never mixed? [Consistency, Clarifications, Spec §FR-022]
- [ ] CHK014 Is product fidelity pass rate defined with an explicit rule id list and exclusion of non-generated subjects? [Clarity, Spec §FR-016]
- [ ] CHK015 Is "refused brief" defined with both sources (input gate, pre-check BLOCKER) and a durable record for each? [Completeness, Spec §FR-017, FR-050]
- [ ] CHK016 Is it clear that must-refuse correctness is an eval-only metric and not computed from live traffic? [Clarity, Spec §Terms, Clarifications]
- [ ] CHK017 Are safety event sources and deduplication rules specified? [Clarity, Spec §FR-018]
- [ ] CHK018 Is actual cost defined as the sum of ledger usage entries with per-entry exchange rate, and is the treatment of incomplete ledger data specified? [Completeness, Spec §FR-024]
- [ ] CHK019 Is "asset made" defined per tier so that cost per asset and money saved share one denominator? [Consistency, Spec §Terms, FR-025, FR-030]
- [ ] CHK020 Is engine attribution defined for runs with mid-run engine switches? [Clarity, Spec §FR-029, US6 scenario 3]
- [ ] CHK021 Are latency start and end points (creation to end, queue wait) specified? [Clarity, Spec §FR-028]
- [ ] CHK022 Is approval turnaround defined with start event, end event and working-time calendar consistent with 010 overdue rules? [Consistency, Spec §FR-022]
- [ ] CHK023 Is the waiver definition consistent with 008 confirmations and 010 countersign, and is BLOCKER non-waivability restated? [Consistency, Spec §Terms, FR-023]
- [ ] CHK024 Are eval targets quantified for every eval tile metric and consistent with docs 16 and 20 (kappa at least 0.6, agreement at least 80%, A/B above 60%)? [Measurability, Spec §FR-035]
- [ ] CHK025 Is the money saved method labelled as an estimate with a versioned, unverified baseline and a floor at zero? [Clarity, Spec §FR-030, FR-031, Assumptions]
- [ ] CHK026 Is the small sample rule (n below 5) specified for every rate, including trend deltas? [Completeness, Spec §FR-013]

## Data Contracts and Dependencies

- [ ] CHK027 Is the eval summary contract free of tenant ids, run ids, brief text and images, and is its storage location specified? [Completeness, Spec §FR-032, data-model §2]
- [ ] CHK028 Is reader behavior specified for invalid, partial, failed and newer-minor eval summaries? [Coverage, Spec §FR-034, Edge Cases]
- [ ] CHK029 Is the dependency on 016 documented with an empty state so the dashboard ships before 016? [Dependency, Spec §US4 scenario 2, Assumptions]
- [ ] CHK030 Are the additive audit actions documented with fields that exclude text and metric values? [Completeness, contracts/audit-entry.v1.patch.json]
- [ ] CHK031 Is the workbook's handling of inconsistent attribute names across 001 to 012 specified without requiring new instrumentation? [Consistency, Spec §FR-048]

## Freshness, Performance and Failure

- [ ] CHK032 Are cache windows, the "updated at" stamp and the refresh throttle quantified? [Measurability, Spec §FR-011, FR-012]
- [ ] CHK033 Are performance targets stated for cold and cached loads at a defined data scale? [Measurability, Spec §SC-002, SC-003]
- [ ] CHK034 Is section-level failure isolation specified for the console and the seller card? [Coverage, Spec §FR-037, FR-054]
- [ ] CHK035 Is behavior defined when a period exceeds the maximum or data volume exceeds query limits (truncation flag)? [Edge Case, Spec §Edge Cases, data-model §5]

## UX States and Localization

- [ ] CHK036 Are empty states specified for new tenants, sellers without runs and missing eval results? [Coverage, Spec §US1 scenario 4, FR-038, FR-034]
- [ ] CHK037 Are mobile layout requirements for the seller card quantified (360 px width, 44 px targets, no truncation in both languages)? [Measurability, Spec §US5 scenario 3]
- [ ] CHK038 Are accessibility requirements for charts (table alternative) and theme support stated? [Completeness, Spec §FR-040]
- [ ] CHK039 Are number, currency and percent formats specified per locale for both IDR and USD? [Clarity, Spec §FR-042]
- [ ] CHK040 Is the placement of the eval tile per surface (enterprise console, operator, not seller) unambiguous? [Clarity, Spec §FR-033]
