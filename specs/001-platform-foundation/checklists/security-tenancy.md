# Security and Tenancy Checklist: Platform Foundation

**Purpose**: Unit tests for the requirements on authentication, tenant isolation, demo policy, run lifecycle integrity, credits and contracts, used by the PR reviewer before and during implementation.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md) | [plan.md](../plan.md)

**Chosen assumptions (no user interaction available)**: focus = security + multi-tenancy + contract integrity (highest risk per constitution II, XI, XIII); depth = standard release gate; audience = PR reviewer; performance tuning and infrastructure (002) excluded.

## Requirement Completeness

- [x] CHK001 Are all sources the tenant id must never be read from enumerated (body, query, browser headers, tool args, MCP args), with no exception? [Completeness, Spec §FR-016]
- [x] CHK002 Is the verification the business service applies to forwarded identity specified (who may call, what is verified, what happens on failure)? [Completeness, Spec §FR-017, Plan R1]
- [x] CHK003 Are requirements defined for suspended tenants (which requests are refused, what the user sees)? [Gap, Data Model §Tenant]
- [x] CHK004 Is the owner-only permission matrix documented for every operation in this feature, including cancel and settings? [Completeness, Spec §FR-014, Data Model]
- [x] CHK005 Are audit requirements listed for every security-relevant action (tenant creation, settings, demo refusal, G1 block)? [Completeness, Spec §FR-063]
- [x] CHK006 Are session lifetime, renewal and invalidation requirements (sign-out, demo flag off, membership removed) all specified? [Completeness, Spec §FR-010, §FR-018]
- [x] CHK007 Are requirements defined for how temporary file links are scoped and how long they live? [Completeness, Spec §FR-020]
- [x] CHK008 Is the seller allowlist format and matching rule (exact email vs domain, case) specified? [Completeness, Spec §FR-011b]

## Requirement Clarity

- [x] CHK009 Is "verified email" defined for the Entra ID claims used to match the seller allowlist? [Clarity, Spec §FR-011a]
- [x] CHK010 Is "not found" versus "forbidden" behavior for cross-tenant resources stated unambiguously for every resource type? [Clarity, Spec §US2]
- [x] CHK011 Is "read-mostly" for demo sessions defined as an explicit allowlist with every permitted write named? [Clarity, Spec §FR-009]
- [x] CHK012 Is "fail closed" for the input gate quantified (timeout value, refusal code)? [Clarity, Spec §FR-054, Plan R12]
- [x] CHK013 Is "about 200 seconds" for stream closure given a tolerance that tests can assert? [Clarity, Spec §FR-043]

## Requirement Consistency

- [x] CHK014 Is the demo membership consistent between spec, data model and seeding (one owner membership in `t-umkm-busari` only)? [Consistency, Spec §FR-008]
- [x] CHK015 Do admission refusal requirements agree on whether a run record exists after a refusal (FR-039 vs FR-053 vs data model)? [Consistency]
- [x] CHK016 Is the events partition exception (by run id) consistent with the "partition starts with tenant id" rule and its ownership check? [Consistency, Spec §FR-019]
- [x] CHK017 Are the event type names identical across spec, schema, examples and error codes? [Consistency, Contracts]
- [x] CHK018 Do credit refund rules agree across blocked, failed, cancelled and restarted runs? [Consistency, Spec §FR-045, §FR-046, §FR-049]

## Acceptance Criteria Quality

- [x] CHK019 Can "100% of cross-tenant negative tests" be traced to an enumerated list of operations and injection vectors? [Measurability, Spec §SC-002]
- [x] CHK020 Is the ledger reconciliation formula stated so SC-008 can be checked objectively? [Measurability, Spec §FR-048]
- [x] CHK021 Is the fairness bound in SC-009 tied to defined weights and concurrency values? [Measurability, Spec §SC-009, Plan R10, R11]

## Scenario and Edge Case Coverage

- [x] CHK022 Are concurrent first sign-ins for the same allowlisted seller covered with an idempotency requirement? [Coverage, Spec §FR-011a]
- [x] CHK025 Are replay requirements defined for Last-Event-ID beyond the latest seq, non-numeric values, and expired history? [Coverage, Spec §Edge Cases, §US3]
- [x] CHK026 Are restart recovery requirements defined for queued and running runs, including terminal event and refund? [Coverage, Spec §FR-046]
- [x] CHK027 Is abuse of the demo and sign-in endpoints (rate limiting, repeated provisioning attempts) addressed or explicitly out of scope? [Gap]

## Non-Functional (Security, Privacy, Observability)

- [x] CHK028 Are requirements stated that traces and logs exclude personal data and free-text input? [Gap, Plan R18]
- [x] CHK029 Is the processing-outside-Indonesia notice requirement stated with where and when it is shown? [Assumption, Spec §Assumptions]
- [x] CHK030 Is the secret that remains (session signing key) documented with storage and justification? [Completeness, Plan §Complexity Tracking]
- [x] CHK031 Are configuration guardrails for model effort ceilings specified as startup failures with clear messages? [Clarity, Spec §FR-061]

## Contracts and Dependencies

- [x] CHK032 Is the evolution rule for the event schema (additive within v1, breaking needs v2) documented? [Completeness, Contracts README]
- [x] CHK033 Are the Cosmos containers this feature needs but 002 provisions (users, usage_ledger) listed as a dependency? [Dependency, Plan R5]
- [x] CHK034 Is the dependency on the Entra ID app registration and caller-trust settings from 002 documented? [Dependency, Plan R1, R3]

Removed by descope (2026-09-30): CHK023 (tenant switch), CHK024 (last Admin).

## Verification against the implementation (2026-09-30)

Every item was checked against the spec and the code on `feat/001-platform-foundation-impl`:

- CHK001, CHK016, CHK019: bodies reject unknown fields (`extra="forbid"`), the web drops inbound `X-JR-*`/`X-User-*`/`X-Tenant-*`, and events are read only after a tenant-partitioned run lookup; `tests/tenancy/test_isolation.py` enumerates operations and injection vectors.
- CHK002, CHK034: `app/core/caller_auth.py` verifies JWKS signature, issuer, audience and trusted `oid` before reading headers; live verification tracked in #19.
- CHK003: suspended tenants get 403 `TENANT_FORBIDDEN` with `details.reason=suspended`; the web shows the localized "tenant suspended" page (`/no-access?reason=suspended`), fixed during this review.
- CHK009: the allowlist matches `preferred_username`, or `email` only when Entra marks the domain verified (`xms_edov`), plus `emailVerified` on the api side.
- CHK013: implemented as an exact, configurable `RUN_STREAM_MAX_SECONDS=200`; the resume test forces short closures.
- CHK015: admission refusals create no run document (asserted in `tests/runs/test_lifecycle.py`).
- CHK027: rate limiting is explicitly out of scope (spec Out of Scope).
- CHK028: `app/core/telemetry.py` only accepts whitelisted `jagarupa.*` attributes.
