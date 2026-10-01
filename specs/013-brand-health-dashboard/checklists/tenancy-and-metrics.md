# Tenancy, Security and Metric Definitions Checklist: Brand Health Dashboard

**Purpose**: Unit tests for the requirements of 013: are tenancy, operator access, privacy, metric definitions and dashboard UX requirements complete, clear, consistent and measurable before implementation.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

**Chosen focus (assumed, user away)**: tenancy and operator security (constitution II, XI), metric definition clarity and consistency with 001 to 011 and docs 16/20/05, and UX states for the seller card, seller dashboard (mobile and desktop web) and operator view. Depth: standard release gate. Audience: reviewer at PR time. Out of focus: 016 eval pipeline internals, visual design details already fixed by the brand guidelines.

## Tenancy and Access Control

- [x] CHK001 Is it explicit that tenant identity for every health operation comes only from the verified session and never from filters, addresses or headers set by the browser? [Completeness, Spec §FR-002]
- [x] CHK002 Is the behavior for filter ids that belong to another tenant specified as indistinguishable from not found? [Clarity, Spec §FR-003]
- [x] CHK003 Are cache isolation requirements defined so that identical filters from two tenants can never share a result? [Completeness, Spec §FR-004]
- [x] CHK004 Are drill-down links required to point only to pages the viewer's tenant can already open? [Coverage, Spec §FR-020, data-model §5]
- [x] CHK005 Is the operator identity source (allowlist, signed session flag, api re-check) specified, including who maintains the allowlist? [Clarity, Spec §FR-005, Clarifications]
- [x] CHK006 Are demo sessions and tenant owners not on the ops allowlist explicitly excluded from operator access, with auditing of refused attempts? [Coverage, Spec §FR-005, US9 scenario 4]
- [x] CHK007 Is the list of data the operator view MUST NOT show complete (brief text, prompts, images, finding text, asset links, member identities)? [Completeness, Spec §FR-006]
- [x] CHK008 Is the operator cross-tenant read justified against constitution II and bounded to aggregates? [Consistency, plan Complexity Tracking]
- [x] CHK009 Are exports required to contain only the caller's tenant data and to be audited without metric values? [Completeness, Spec §FR-007, FR-041]
- [x] CHK010 Is the read-only nature of every health operation and its demo policy stated, including the audit write as the only side effect? [Clarity, Spec §FR-053]

## Metric Definitions

- [x] CHK011 Are first-pass and final compliance defined on stored Guardian stages (loop 0 in-loop pass; every final subject pass) rather than on events with short retention? [Clarity, Spec §Terms, research R4]
- [x] CHK012 Is it unambiguous which runs are excluded from quality rates (cancelled, platform failures) and where the platform failure codes are listed? [Clarity, Spec §Terms, data-model §4]
- [x] CHK014 Is product fidelity pass rate defined with an explicit rule id list and exclusion of non-generated subjects? [Clarity, Spec §FR-016]
- [x] CHK015 Is "refused brief" defined with both sources (input gate, pre-check BLOCKER) and a durable record for each? [Completeness, Spec §FR-017, FR-050]
- [x] CHK016 Is it clear that must-refuse correctness is an eval-only metric and not computed from live traffic? [Clarity, Spec §Terms, Clarifications]
- [x] CHK017 Are safety event sources and deduplication rules specified? [Clarity, Spec §FR-018]
- [x] CHK018 Is actual cost defined as the sum of ledger usage entries with per-entry exchange rate, and is the treatment of incomplete ledger data specified? [Completeness, Spec §FR-024]
- [x] CHK019 Is "asset made" (seller approval) defined so that cost per asset and money saved share one denominator? [Consistency, Spec §Terms, FR-025, FR-030]
- [x] CHK020 Is engine attribution defined for runs with mid-run engine switches? [Clarity, Spec §FR-029, US6 scenario 3]
- [x] CHK021 Are latency start and end points (creation to end, queue wait) specified? [Clarity, Spec §FR-028]
- [x] CHK024 Are eval targets quantified for every eval tile metric and consistent with docs 16 and 20 (kappa at least 0.6, agreement at least 80%, A/B above 60%)? [Measurability, Spec §FR-035]
- [x] CHK025 Is the money saved method labelled as an estimate with a versioned, unverified baseline and a floor at zero? [Clarity, Spec §FR-030, FR-031, Assumptions]
- [x] CHK026 Is the small sample rule (n below 5) specified for every rate, including trend deltas? [Completeness, Spec §FR-013]

## Data Contracts and Dependencies

- [x] CHK027 Is the eval summary contract free of tenant ids, run ids, brief text and images, and is its storage location specified? [Completeness, Spec §FR-032, data-model §2]
- [x] CHK028 Is reader behavior specified for invalid, partial, failed and newer-minor eval summaries? [Coverage, Spec §FR-034, Edge Cases]
- [x] CHK029 Is the dependency on 016 documented with an empty state so the dashboard ships before 016? [Dependency, Spec §US4 scenario 2, Assumptions]
- [x] CHK030 Are the additive audit actions documented with fields that exclude text and metric values? [Completeness, contracts/audit-entry.v1.patch.json]
- [x] CHK031 Is the workbook's handling of inconsistent attribute names across 001 to 011 specified without requiring new instrumentation? [Consistency, Spec §FR-048]

## Freshness, Performance and Failure

- [x] CHK032 Are cache windows, the "updated at" stamp and the refresh throttle quantified? [Measurability, Spec §FR-011, FR-012]
- [x] CHK033 Are performance targets stated for cold and cached loads at a defined data scale? [Measurability, Spec §SC-002, SC-003]
- [x] CHK034 Is section-level failure isolation specified for the seller dashboard and the seller card? [Coverage, Spec §FR-037, FR-054]
- [x] CHK035 Is behavior defined when a period exceeds the maximum or data volume exceeds query limits (truncation flag)? [Edge Case, Spec §Edge Cases, data-model §5]

## UX States and Localization

- [x] CHK036 Are empty states specified for new tenants, sellers without runs and missing eval results? [Coverage, Spec §US1 scenario 4, FR-038, FR-034]
- [x] CHK037 Are mobile layout requirements for the seller card quantified (360 px width, 44 px targets, no truncation in both languages)? [Measurability, Spec §US5 scenario 3]
- [x] CHK038 Are accessibility requirements for charts (table alternative) and theme support stated? [Completeness, Spec §FR-040]
- [x] CHK039 Are number, currency and percent formats specified per locale for both IDR and USD? [Clarity, Spec §FR-042]
- [x] CHK040 Is the placement of the eval tile per surface (seller dashboard and operator view, not the home card) unambiguous? [Clarity, Spec §FR-033]

## Removed by descope (2026-09-30)

CHK013, CHK022, CHK023 removed (approval first-time-right, Compliance turnaround and waivers no longer exist).
