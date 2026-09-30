# Security, Tenancy and Privacy Checklist: Smart Asset Library

**Purpose**: Unit tests for the requirements (not the implementation) covering tenant isolation, privacy and consent (UU PDP), safety screening, data residency, demo policy and cost bounds of the library.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

**Chosen focus and assumptions (autonomous run, no user input)**: depth = release gate before parallel implementation; audience = reviewer of the spec and plan PR; focus = tenancy (constitution II), privacy and consent (XI), safety (V thresholds), residency disclosure, demo policy, contract freeze (XIII). Items reference spec sections; `[Gap]` marks requirements found missing (fixed in the spec before this checklist was closed).

## Tenant Isolation

- [x] CHK001 Is it specified that no library operation accepts a tenant identifier from the request, and that the tenant comes only from the session? [Clarity, Spec §FR-004, §FR-027, §FR-049]
- [x] CHK002 Are all four stores (records, files, index, read links) required to be tenant-scoped with a defined mechanism each? [Completeness, Spec §FR-049, Plan Constitution Check II]
- [x] CHK003 Is the response for another tenant's asset or product defined as not found without disclosure? [Clarity, Spec §FR-049]
- [x] CHK004 Does the cross-tenant negative test requirement enumerate every operation, including search, find similar and read links? [Coverage, Spec §FR-050]
- [x] CHK005 Is it required that index queries cannot be built without a tenant filter? [Clarity, Spec §FR-027, Research R10]
- [x] CHK006 Is the behavior defined when the session tenant switches during an upload? [Edge Case, Spec Edge Cases]
- [x] CHK007 Is content-hash dedupe scoped to the tenant so hashes never reveal another tenant's files? [Clarity, Spec §FR-020]
- [x] CHK008 Is isolation success measurable (zero leaks, on every PR and on dev)? [Measurability, Spec §SC-009]

## Privacy and Consent (UU PDP)

- [x] CHK009 Is the default consent state for detected people, and its effect on composition eligibility, unambiguous? [Clarity, Spec §FR-040, §FR-042, Clarifications]
- [x] CHK010 Are staff and owner photos required to carry a consent decision even when no people are counted? [Edge Case, Spec §FR-041]
- [x] CHK011 Is face recognition and storage of identity attributes explicitly prohibited? [Completeness, Spec §FR-043]
- [x] CHK012 Are descriptions and index entries required to exclude names, phone numbers and addresses? [Completeness, Spec §FR-013, §FR-025]
- [x] CHK013 Is location metadata removal required for both the original and derived copies? [Completeness, Spec §FR-006]
- [x] CHK014 Is the cross-border processing notice required on the upload screens with the regions named? [Completeness, Spec §FR-044, Constitution XI]
- [x] CHK015 Are consent changes required to record actor and time and write an audit entry? [Traceability, Spec §FR-040, §FR-051]
- [x] CHK016 Is the deletion scope (all files, index entry, tombstone contents) and its time bound defined? [Measurability, Spec §FR-037, §SC-011]
- [x] CHK017 Is retention of non-deleted assets stated? [Gap, fixed: Spec Assumptions]
- [x] CHK018 Is the retention of quarantined originals bounded? [Clarity, Spec §FR-012]

## Safety Screening

- [x] CHK019 Are the Content Safety severity thresholds and their outcomes specified consistently with constitution V? [Consistency, Spec §FR-012]
- [x] CHK020 Is the safety screen required to run before any other model call? [Clarity, Spec §FR-012]
- [x] CHK021 Is fail-closed behavior defined when the safety service is unavailable? [Gap, fixed: Research R5; Spec edge case covers model unavailability generally]
- [x] CHK022 Are quarantined assets excluded from thumbnails, search, read links and composition? [Coverage, Spec §FR-012, §FR-038, §FR-042]

## Demo and Roles

- [x] CHK023 Are the demo allowlist additions enumerated and is delete explicitly refused? [Completeness, Spec §FR-048, Research R13]
- [x] CHK024 Are library permissions (owner only, demo limits) consistent with the 001 permission model? [Consistency, Spec §FR-047]
- [x] CHK025 Is demo seed data required to be fictional or consented with no customer data? [Completeness, Spec §FR-055, Assumptions]

## Cost and Abuse Bounds

- [x] CHK026 Are batch, file-size, active-asset and rolling ingest caps quantified and configuration-driven? [Measurability, Spec §FR-003, §FR-005]
- [x] CHK027 Is it required that caps are enforced before file bytes are transferred? [Clarity, Spec §FR-003]
- [x] CHK028 Is model usage required to be recorded even though ingest costs 0 credits? [Completeness, Spec §FR-008]
- [x] CHK029 Are model and effort choices consistent with constitution IX (Luna `xhigh`, Sol `high` fallback only)? [Consistency, Spec §FR-011, §FR-013]
- [x] CHK030 Is a cost per photo target stated and measurable? [Measurability, Spec §SC-012]

## Contracts and Residency

- [x] CHK031 Is the LibraryAsset record required to be frozen, flat and additive-only, with the fields later features need? [Completeness, Spec §FR-053]
- [x] CHK032 Is the new progress event required to carry no tenant ids, links or binaries? [Clarity, Spec §FR-010]
- [x] CHK033 Is it explicit which data leaves Indonesia (pixels for processing, derived text and vectors in Sweden) and which stays (originals, working copies, cutouts, records)? [Completeness, Spec §FR-006, §FR-025, §FR-044]
- [x] CHK034 Is the index extension required to be additive so no recreate is needed on `dev`? [Clarity, Spec §FR-026]
