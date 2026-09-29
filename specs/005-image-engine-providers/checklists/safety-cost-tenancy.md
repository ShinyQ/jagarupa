# Safety, Cost and Tenancy Checklist: Image Engine Providers

**Purpose**: Unit-test the requirements (not the implementation) for image safety, quota and cost ceilings, provenance and tenant isolation before implementation.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

Chosen focus and assumptions (autonomous run, no user questions): audience is the PR reviewer; depth is release gate; focus areas are image safety for engines without a verified filter (constitution V, XI; risk R24), model and cost ceilings with quota protection (IX; R02, R25), provenance and auditability (VIII, X) and tenancy (II), because an engine layer can leak unscreened images, overspend quota or credits, or mix tenants. UX and i18n are covered by [ux-i18n.md](ux-i18n.md).

## Image safety

- [x] CHK001 Is it unambiguous which engines require Content Safety on every output, and how an engine's filter status changes? [Clarity, Spec §FR-043, §FR-049, Clarifications]
- [x] CHK002 Are drafts, refines, finals and streamed partial frames all explicitly covered by the mandatory analysis? [Coverage, Spec §FR-043, US2 AS3]
- [x] CHK003 Are severity thresholds consistent with constitution V (0 pass, 2 needs_review, 4+ discard) rather than doc 13's stricter reading? [Consistency, Spec §FR-045, Research R9]
- [x] CHK004 Is the behavior of a severity-2 output defined for display and later export? [Completeness, Spec §FR-045]
- [x] CHK005 Is the retry rule after a block bounded (one safer retry, then blocked run with refund) and is looping around a filter prohibited? [Clarity, Spec §FR-046]
- [x] CHK006 Is fail-closed behavior defined for Content Safety errors and timeouts, including what happens to the image bytes? [Edge Case, Spec §FR-047, Edge Cases]
- [x] CHK007 Is prompt screening before calls to unfiltered engines required, with the blocklists named? [Completeness, Spec §FR-044]
- [x] CHK008 Is the size limit of the analysis service handled (reduced copy) without storing unanalyzed originals? [Edge Case, Spec Edge Cases]
- [x] CHK009 Is enforcement required at a level no adapter can bypass, and is there a CI check for it? [Measurability, Spec §FR-043, §FR-062]
- [x] CHK010 Are logos prohibited as references and text-free base images required at the layer level? [Completeness, Spec §FR-031]
- [x] CHK011 Is the retention of discarded images defined (never stored) and are safety decisions audited without bytes? [Clarity, Spec §FR-048]

## Quota, cost and credits

- [x] CHK012 Is the per-engine pacing requirement measurable (rolling 60 s window, concurrency default)? [Measurability, Spec §FR-034, SC-004]
- [x] CHK013 Is weighted fairness across tenants tied to the same tier weights as the 001 fair queue? [Consistency, Spec §FR-035]
- [x] CHK014 Are 429 handling, retry count, jitter and the 45 s wait budget specified, and is waiting excluded from refine loops? [Clarity, Spec §FR-036, §FR-037, Clarifications]
- [x] CHK015 Are fallback eligibility rules complete (platform switch, consent, allowlist, availability, preview gate, capabilities, remaining reservation)? [Completeness, Spec §FR-039, §FR-040]
- [x] CHK016 Is the no-consent path bounded in time with a defined terminal code and refund? [Edge Case, Spec §FR-042]
- [x] CHK017 Is the quality ceiling per tier stated as data and enforced by refusal (never `high` for UMKM)? [Consistency, Spec §FR-021, §FR-022, Constitution III, IX]
- [x] CHK018 Is it clear which figure users see (typical IDR) versus what is reserved (maximum credits)? [Clarity, Spec §FR-016, §FR-018]
- [x] CHK019 Are settlement rules defined for discarded outputs, fallbacks priced by the serving engine, and caps at the reservation? [Completeness, Spec §FR-020]
- [x] CHK020 Is the FX rate and price source configuration with a replacement path from measured parity prices? [Completeness, Spec §FR-017, §FR-060]
- [x] CHK021 Are cost targets (UMKM about USD 0.14 per run, enterprise hero about USD 1.7) traceable to a measurable criterion? [Measurability, SC-008]
- [x] CHK022 Is behavior defined when the configured rate exceeds real quota or capacity is zero? [Edge Case, Spec Edge Cases, §FR-037]

## Provenance and auditability

- [x] CHK023 Is it required that raw outputs are stored unmodified so any C2PA manifest survives, and that working copies carry the AI source marker? [Completeness, Spec §FR-050]
- [x] CHK024 Are the fields of the provenance summary that later features copy onto assets enumerated and frozen? [Completeness, Spec §FR-052, contracts/image-provenance.v1]
- [x] CHK025 Is every engine switch required to be visible and recorded on the run and generations? [Consistency, Spec §FR-041, Constitution IX]
- [x] CHK026 Are telemetry attributes enumerated and are prompt text, image bytes and signed URLs excluded? [Clarity, Spec §FR-056]
- [x] CHK027 Is usage capture required even for discarded outputs so cost reports are complete? [Coverage, Spec §FR-054]

## Tenancy and data residency

- [x] CHK028 Is it specified that no engine, estimate, settings or generation operation accepts a tenant identifier from the request? [Clarity, Spec §FR-010]
- [x] CHK029 Do cross-tenant negative tests cover generations, raw and working images, usage entries, estimates and engine operations? [Coverage, Spec §FR-063]
- [x] CHK030 Are image reads restricted to short-lived per-file links after a tenant check? [Completeness, Spec §FR-053]
- [x] CHK031 Is the storage location per tier (UMKM prefix, enterprise container) specified for raw generations? [Clarity, Spec §FR-050]
- [x] CHK032 Is processing outside Indonesia (East US 2, East US for MAI) covered by the existing disclosure and named for MAI? [Assumption, Plan Constitution Check XI]
- [x] CHK033 Are demo sessions' allowed and refused actions for this feature explicit? [Completeness, Spec US5 AS6, §FR-058]
- [x] CHK034 Is retention of raw generations and partial frames stated? [Completeness, Spec Assumptions]
