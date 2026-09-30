# Privacy, Safety and Tenancy Checklist: Voice Brief (Bahasa)

**Purpose**: Unit tests for the requirements on UU PDP consent and retention, audio handling, G1 and claims screening, model use and tenant isolation: are they complete, clear, consistent and measurable.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

**Chosen focus (assumed, user away)**: security and privacy (constitution XI, UU PDP), guardrails and rules (III, G1 layer), tenancy (II), model and cost ceilings (IX). Depth: standard. Audience: reviewer at PR time and before the demo.

## Consent and Disclosure

- [ ] CHK001 Does the consent requirement list every processing location (Speech region, model region, storage region) and is the location value tied to configuration rather than fixed text? [Completeness, Spec §FR-038, contracts/infra-additions.md]
- [ ] CHK002 Is consent versioning defined, including what happens to open drafts and the mic when the version changes? [Clarity, Spec §FR-039, US4]
- [ ] CHK003 Is withdrawal behavior complete (drafts deleted, mic disabled, audit) and is the demo exception stated consistently in spec, OpenAPI and allowlist? [Consistency, Spec §FR-040, FR-047, openapi.voice.yaml]
- [ ] CHK004 Is the relationship between the voice consent and the 001 first sign-in notice specified (both updated, which one gates recording)? [Clarity, Spec §FR-043]
- [ ] CHK005 Are requirements defined for sellers who speak other people's personal data (names, phones, addresses)? [Coverage, Spec §Edge Cases, FR-012]

## Audio and Transcript Retention

- [ ] CHK006 Is "audio never stored" stated for every sink (Blob, Cosmos, disk, logs, traces, request middleware, error reports)? [Completeness, Spec §FR-011, FR-042]
- [ ] CHK007 Is the 24 hour draft lifetime measurable and consistent between spec, data model (container TTL) and config schema (`draftTtlHours`)? [Consistency, Spec §FR-041, data-model §1, §6]
- [ ] CHK008 Is the retention of the accepted transcript after a run started defined and justified (run retention, audit)? [Clarity, Spec §FR-036, Clarifications]
- [ ] CHK009 Is it specified what the browser keeps and when it must drop the recording? [Completeness, Spec §FR-004]
- [ ] CHK010 Is Speech service data logging required to stay off, and is that a requirement or only an assumption? [Ambiguity, Spec §Assumptions]

## Screening and Rules

- [ ] CHK011 Is the order "screening before any language model call" stated for both the first transcript and every edit? [Completeness, Spec §FR-017, US3]
- [ ] CHK012 Is the reclassification rule (blocklist term that is a claims lexicon term becomes a finding) unambiguous about which blocklist items qualify? [Clarity, Spec §FR-019, research R6]
- [ ] CHK013 Are fail-closed requirements defined for both G1 errors and rules pack unavailability? [Coverage, Spec §FR-020, contracts/error-codes.md]
- [ ] CHK014 Do voice findings use the same rule ids, severities, advice label and fix hints as typed pre-check findings? [Consistency, Spec §FR-018, US3 AS3]
- [ ] CHK015 Is it explicit that voice can never create MAJOR confirmations, enable halal display without a certificate or set registrations not on file? [Completeness, Spec §FR-024, FR-030, US3 AS4]
- [ ] CHK016 Is "claims carried verbatim" testable (what counts as softening, splitting or dropping)? [Measurability, Spec §FR-027, SC-004]
- [ ] CHK017 Are must-refuse success thresholds (100%) aligned with constitution X and the golden voice set composition? [Consistency, Spec §SC-004, FR-052]

## Model Use and Cost

- [ ] CHK018 Are the model, effort, fallback and repair rules for mapping identical to the 006 Brief agent rules? [Consistency, Spec §FR-022]
- [ ] CHK019 Is the transcript required to be treated as untrusted input in the mapping prompt? [Completeness, Spec §FR-023, research R7]
- [ ] CHK020 Is the 0 credit decision reconciled with constitution IX ("every run shows an IDR estimate") by stating voice is not a run and usage is still recorded? [Consistency, Spec §FR-044, plan Constitution Check IX]
- [ ] CHK021 Are the daily and per-minute limits defined with scope, reset time zone and what counts toward them? [Clarity, Spec §FR-045, FR-013]

## Tenancy and Identity

- [ ] CHK022 Is tenant and user scoping defined for every voice operation, including "current draft" lookup? [Completeness, Spec §FR-053, openapi.voice.yaml]
- [ ] CHK023 Is it specified that product candidates come only from the caller tenant and are validated in code? [Completeness, Spec §FR-026]
- [ ] CHK024 Is admission's ownership, expiry and single-use check on `voiceBriefId` fully specified with error codes? [Completeness, Spec §FR-035, FR-037, contracts/error-codes.md]
- [ ] CHK025 Are cross-tenant negative test cases enumerated (read, map, confirm, discard, admit, mapping input)? [Coverage, Spec §FR-053]
- [ ] CHK026 Is the demo sample clip restricted to demo sessions on both web and api, and is its content requirement (fictional, consented) stated? [Completeness, Spec §FR-048, research R13]

## Infrastructure

- [ ] CHK027 Is the optional dedicated Speech resource defined with name, kind, local auth, role and flag, and is its default off? [Completeness, contracts/infra-additions.md, Clarifications]
- [ ] CHK028 Is the unverified Speech availability tracked as an assumption with a spike and a documented fallback region decision path? [Traceability, Spec §Assumptions, research S12]
- [ ] CHK029 Is keyless authentication required for both the shared and the dedicated Speech path? [Consistency, Spec §FR-009, contracts/infra-additions.md]

## Notes

- Items reference spec sections, plan artifacts or markers; findings are resolved in `/speckit.analyze`.
