# Security, Tenancy and Operations Checklist: Infrastructure and Delivery (dev)

**Purpose**: Unit tests for the requirements (not the implementation) covering security posture, tenancy boundaries, compliance (UU PDP, model ceilings) and operational readiness of the dev environment.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

**Chosen focus and assumptions (autonomous run, no user input)**: depth = release gate for the first provisioning of `dev`; audience = reviewer of the infra PR; focus areas = identity and secrets, network exposure, tenancy, model and cost ceilings, data residency, operability (preflight, idempotency, teardown). UX is out of focus (no new UI). Items reference spec sections; `[Gap]` marks requirements found missing.

## Identity and Secrets

- [x] CHK001 Is every service-to-service access path required to be keyless, with the exceptions enumerated? [Completeness, Spec §FR-024, §FR-012]
- [x] CHK002 Are all role assignments specified per principal, role and scope, including cross-region ones? [Completeness, Spec §FR-025]
- [x] CHK003 Is the pipeline identity's scope, credential type and federated subject specified precisely? [Clarity, Spec §FR-044]
- [x] CHK004 Is it specified that the pipeline identity cannot modify directory objects (app registrations)? [Clarity, Plan Complexity Tracking, Research R3]
- [x] CHK005 Are secret generation, storage location, consumption path and log redaction all specified? [Completeness, Spec §FR-033]
- [x] CHK006 Is MCP key rotation specified with a no-downtime window? [Coverage, Spec Edge Cases]
- [x] CHK007 Is the web sign-in credential required to be a federated credential with no client secret? [Clarity, Spec §FR-028]
- [x] CHK008 Is the behavior defined when the tenant refuses app registration creation? [Edge Case, Spec §FR-030]
- [x] CHK009 Are the trusted caller ids for the api (web identity plus named Operators) specified, and is their source defined? [Clarity, Spec §FR-027]

## Network Exposure

- [x] CHK010 Is api ingress required to be internal-only with a verifiable acceptance test from outside Azure? [Measurability, Spec §FR-009, §SC-005]
- [x] CHK011 Is mcp exposure (public, key required, HTTPS only, allowed hosts) fully specified? [Completeness, Spec §FR-009, §FR-031, US3-3]
- [x] CHK012 Is blob CORS restricted to the web origin only? [Clarity, Spec §FR-010]
- [x] CHK013 Is the exclusion of pilot network hardening explicit and non-blocking for dev? [Scope, Spec §FR-063]

## Tenancy

- [x] CHK014 Are all tenant-owned Cosmos containers required to start their partition key with `/tenantId` (events by `/runId`)? [Consistency, Spec §FR-011, Constitution II]
- [x] CHK015 Is seeding restricted to the fixed demo tenant `t-umkm-busari`, and required never to overwrite user changes? [Clarity, Spec §FR-038]
- [x] CHK016 Is running 001's live cross-tenant suite against dev after deploy required by the spec, not only the plan? [Coverage, Plan Testing]
- [x] CHK017 Is it explicit that External ID and Google sign-in are never provisioned and that the allowlist applies to Entra ID accounts? [Traceability, Spec §FR-029]

## Model, Safety and Cost Ceilings

- [x] CHK018 Are effort ceilings and the `gpt-6-astra` ban enforced before provisioning with a defined error? [Completeness, Spec US2-3, §FR-036]
- [x] CHK019 Is the guardrail configuration specified per category, direction and threshold, with a fallback when attachment is refused? [Clarity, Spec §FR-017]
- [x] CHK020 Is the image quota cap for automated tests quantified (at most 1 image run, no retries)? [Measurability, Spec §FR-048, §FR-049]
- [x] CHK021 Are budget amount, thresholds and recipients specified, and is the lack of a daily grain addressed? [Completeness, Spec §FR-056, §FR-054]
- [x] CHK022 Is it specified that budget alerts never stop resources automatically? [Clarity, Spec Assumptions]

## Data Residency and Privacy

- [x] CHK023 Are all data stores required in Indonesia Central, with processing regions listed? [Consistency, Spec §FR-006 to §FR-013, Constitution XI]
- [x] CHK024 Is sensitive telemetry content recording limited to dev? [Clarity, Spec §FR-052]
- [x] CHK025 Does teardown export exclude transient run events and include what must be kept? [Completeness, Spec §FR-059]

## Operability

- [x] CHK026 Are preflight checks enumerated with their failure conditions and a time bound? [Completeness, Spec §FR-036, §SC-008]
- [x] CHK027 Is idempotency of provisioning, post-provision steps and seeding measurable? [Measurability, Spec §FR-005, §SC-002, §FR-037]
- [x] CHK028 Is role propagation delay handled with a bounded retry? [Edge Case, Spec §FR-037]
- [x] CHK029 Is teardown scope (keep RG, tags, RBAC, identities) explicit and verifiable? [Clarity, Spec §FR-064, §FR-060]
- [x] CHK030 Are region-unavailability fallbacks defined as parameter changes only? [Coverage, Spec §FR-003, Edge Cases]
- [x] CHK031 Is the in-flight run loss on api redeploy disclosed to the Operator? [Edge Case, Spec Edge Cases]

## Notes

- CHK016 was a gap in the first pass (only in the plan); resolved by adding the live cross-tenant step to FR-048.
