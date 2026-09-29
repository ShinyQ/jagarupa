# Security and Tenancy Checklist: Platform Foundation

**Purpose**: Unit tests for the requirements on authentication, tenant isolation, demo policy, run lifecycle integrity, credits and contracts, used by the PR reviewer before and during implementation.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md) | [plan.md](../plan.md)

**Chosen assumptions (no user interaction available)**: focus = security + multi-tenancy + contract integrity (highest risk per constitution II, XI, XIII); depth = standard release gate; audience = PR reviewer; performance tuning and infrastructure (002) excluded.

## Requirement Completeness

- [ ] CHK001 Are all sources the tenant id must never be read from enumerated (body, query, browser headers, tool args, MCP args) and is the single switch exception bounded? [Completeness, Spec §FR-016]
- [ ] CHK002 Is the verification the business service applies to forwarded identity specified (who may call, what is verified, what happens on failure)? [Completeness, Spec §FR-017, Plan R1]
- [ ] CHK003 Are requirements defined for suspended tenants (which requests are refused, what the user sees)? [Gap, Data Model §Tenant]
- [ ] CHK004 Is the full permission matrix per role documented for every operation in this feature, including cancel and members? [Completeness, Spec §FR-014, Data Model]
- [ ] CHK005 Are audit requirements listed for every security-relevant action (tenant creation, switch, settings, membership, demo refusal, G1 block)? [Completeness, Spec §FR-063]
- [ ] CHK006 Are session lifetime, renewal and invalidation requirements (sign-out, demo flag off, membership removed) all specified? [Completeness, Spec §FR-010, §FR-018]
- [ ] CHK007 Are requirements defined for how temporary file links are scoped and how long they live? [Completeness, Spec §FR-020]
- [ ] CHK008 Is the seller allowlist format and matching rule (exact email vs domain, case) specified? [Completeness, Spec §FR-011b]

## Requirement Clarity

- [ ] CHK009 Is "verified email" defined for each identity provider used to match allowlist and pending memberships? [Clarity, Spec §FR-011a, §FR-015]
- [ ] CHK010 Is "not found" versus "forbidden" behavior for cross-tenant resources stated unambiguously for every resource type? [Clarity, Spec §US2]
- [ ] CHK011 Is "read-mostly" for demo sessions defined as an explicit allowlist with every permitted write named? [Clarity, Spec §FR-009]
- [ ] CHK012 Is "fail closed" for the input gate quantified (timeout value, refusal code)? [Clarity, Spec §FR-054, Plan R12]
- [ ] CHK013 Is "about 200 seconds" for stream closure given a tolerance that tests can assert? [Clarity, Spec §FR-043]

## Requirement Consistency

- [ ] CHK014 Are demo tenant memberships consistent between spec, data model and seeding (owner in UMKM, marketing plus compliance in bank)? [Consistency, Spec §FR-008]
- [ ] CHK015 Do admission refusal requirements agree on whether a run record exists after a refusal (FR-039 vs FR-053 vs data model)? [Consistency]
- [ ] CHK016 Is the events partition exception (by run id) consistent with the "partition starts with tenant id" rule and its ownership check? [Consistency, Spec §FR-019]
- [ ] CHK017 Are the event type names identical across spec, schema, examples and error codes? [Consistency, Contracts]
- [ ] CHK018 Do credit refund rules agree across blocked, failed, cancelled and restarted runs? [Consistency, Spec §FR-045, §FR-046, §FR-049]

## Acceptance Criteria Quality

- [ ] CHK019 Can "100% of cross-tenant negative tests" be traced to an enumerated list of operations and injection vectors? [Measurability, Spec §SC-002]
- [ ] CHK020 Is the ledger reconciliation formula stated so SC-008 can be checked objectively? [Measurability, Spec §FR-048]
- [ ] CHK021 Is the fairness bound in SC-009 tied to defined weights and concurrency values? [Measurability, Spec §SC-009, Plan R10, R11]

## Scenario and Edge Case Coverage

- [ ] CHK022 Are concurrent first sign-ins for the same allowlisted seller covered with an idempotency requirement? [Coverage, Spec §FR-011a]
- [ ] CHK023 Are requirements defined for a tenant switch while a stream of the previous tenant is open? [Coverage, Spec §Edge Cases]
- [ ] CHK024 Are last-Admin removal and self-demotion scenarios specified? [Coverage, Spec §FR-015a]
- [ ] CHK025 Are replay requirements defined for Last-Event-ID beyond the latest seq, non-numeric values, and expired history? [Coverage, Spec §Edge Cases, §US3]
- [ ] CHK026 Are restart recovery requirements defined for queued and running runs, including terminal event and refund? [Coverage, Spec §FR-046]
- [ ] CHK027 Is abuse of the demo and sign-in endpoints (rate limiting, repeated provisioning attempts) addressed or explicitly out of scope? [Gap]

## Non-Functional (Security, Privacy, Observability)

- [ ] CHK028 Are requirements stated that traces and logs exclude personal data and free-text input? [Gap, Plan R18]
- [ ] CHK029 Is the processing-outside-Indonesia notice requirement stated with where and when it is shown? [Assumption, Spec §Assumptions]
- [ ] CHK030 Are the secrets that remain (session signing key, conditional OIDC client secret) documented with storage and justification? [Completeness, Plan §Complexity Tracking]
- [ ] CHK031 Are configuration guardrails for model effort ceilings specified as startup failures with clear messages? [Clarity, Spec §FR-061]

## Contracts and Dependencies

- [ ] CHK032 Is the evolution rule for the event schema (additive within v1, breaking needs v2) documented? [Completeness, Contracts README]
- [ ] CHK033 Are the Cosmos containers this feature needs but 002 provisions (users, usage_ledger) listed as a dependency? [Dependency, Plan R5]
- [ ] CHK034 Is the dependency on identity provider app registrations and caller-trust settings from 002 documented? [Dependency, Plan R1, R3]
