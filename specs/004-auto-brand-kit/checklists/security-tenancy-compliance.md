# Security, Tenancy and Compliance Checklist: Auto Brand Kit

**Purpose**: Unit-test the requirements (not the implementation) for tenancy isolation, privacy, regulated data and rules-as-data before implementation.
**Created**: 2026-09-30
**Feature**: [spec.md](../spec.md)

Chosen focus and assumptions (autonomous run, no user questions): audience is the PR reviewer; depth is release gate; focus areas are tenancy isolation (constitution II), privacy and data residency (XI), regulated halal/BPOM data (III, VI) and model ceilings (IX), because those are where a brand kit can leak data or mislead a seller. UX and i18n are covered by [ux-i18n.md](ux-i18n.md).

## Tenancy isolation

- [x] CHK001 Is it specified that no brand operation accepts a tenant identifier from the request and that the tenant comes only from the session? [Clarity, Spec §FR-053]
- [x] CHK002 Does the cross-tenant requirement enumerate every operation, including kit start with foreign asset ids, resolve, brand book links and regulated data? [Coverage, Spec §FR-054]
- [x] CHK003 Is the response for another tenant's resources defined as indistinguishable from nonexistent? [Clarity, Spec §FR-053, contracts/error-codes.md]
- [x] CHK004 Are kit input assets required to be re-checked for tenant ownership and eligibility at admission and again at run start? [Completeness, Spec §FR-002, contracts/error-codes.md BRANDKIT_INPUT_INELIGIBLE]
- [x] CHK005 Is it specified where brand kit files live so that UMKM files never enter the shared enterprise knowledge source? [Completeness, Spec §FR-047, Research R9]
- [x] CHK006 Are events required to exclude tenant ids, colors, text and links? [Clarity, contracts/run-event.brandkit.patch.json]

## Privacy and residency

- [x] CHK007 Is the disclosure of processing outside Indonesia required before the first kit run, with what stays in Indonesia Central stated? [Completeness, Spec §FR-056]
- [x] CHK008 Are people photos without granted consent excluded from model input? [Coverage, Spec §FR-002, §FR-016]
- [x] CHK009 Are free-text answers required to pass the input gate before any model call? [Coverage, Spec Edge Cases, §FR-005]
- [x] CHK010 Is the handling of prohibited or restricted product categories defined (block with neutral explanation)? [Edge Case, Spec Edge Cases, contracts/catalogs.md]
- [x] CHK011 Is it specified that the logo is never sent to an image generation model or regenerated? [Clarity, Spec §FR-012]
- [x] CHK012 Is it defined whether regulated numbers appear in the brand book file? [Clarity, Spec §FR-046]

## Regulated data (halal, BPOM, PIRT)

- [x] CHK013 Is the scope of halal certificates (brand level, covered products) and registrations (per product) unambiguous? [Clarity, Spec §FR-048, Clarifications]
- [x] CHK014 Are format patterns and expiry rules specified as configuration, not code? [Consistency, Spec §FR-049, Constitution III]
- [x] CHK015 Is "verified: false" plus "advice, not legal clearance" required on every surface that shows regulated data? [Completeness, Spec §FR-051]
- [x] CHK016 Is the behavior for expired certificates defined for resolve and for reminders? [Edge Case, Spec §FR-051, US4 scenario 3]
- [x] CHK017 Is attestation required on every regulated save and is each save audited with before and after? [Completeness, Spec §FR-050]
- [x] CHK018 Is it specified that halal and registration hard gates remain active even when the seller answered "Belum ada"? [Coverage, US4 scenario 5]
- [x] CHK019 Is demo behavior for regulated writes defined? [Completeness, Spec §FR-055]

## Rules as data and model ceilings

- [x] CHK020 Are the UMKM rubric values (weights, pass mark, loop cap, gates, forbidden colors) specified as template data with tier differences only in data? [Consistency, Spec §FR-025 to §FR-028, Constitution III]
- [x] CHK021 Is the behavior for rules packs not yet authored by 008 defined (unresolved placeholders, not dropped)? [Edge Case, Spec §FR-030]
- [x] CHK022 Are model deployments and efforts for both calls pinned, with fallback, and is any image model call excluded? [Clarity, Spec §FR-015, Plan Constraints]
- [x] CHK023 Is it specified that models cannot introduce colors or fonts and that the validator enforces it? [Measurability, Spec §FR-016, §FR-024, SC-003]
- [x] CHK024 Are kit run caps and 0-credit accounting specified with refusal messages? [Completeness, Spec §FR-006]
- [x] CHK025 Are audit entries defined for confirm, rollback, discard, regulated update and auto-start? [Coverage, Spec §FR-037, §FR-040, §FR-050, Data Model]

## Notes

- All items pass after the analyze pass; any future spec change touching tenancy, regulated data or model use must re-run this checklist.
